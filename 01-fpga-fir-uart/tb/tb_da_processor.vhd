-- tb_da_processor.vhd -- DA core vs golden-model vectors (impulse, step, DC, boundary,
-- 30+400 Hz two-tone, 5000 seeded random samples), plus cycle count, back-to-back
-- operation, mid-computation reset and the 'primed' flag. Writes the RTL outputs to CSV.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
use work.filter_pkg.all;

entity tb_da_processor is
  generic (G_VECTORS : string := "tb/vectors/da_vectors.txt";
           G_OUT_CSV : string := "results/sim/da_rtl_outputs.csv");
end entity;

architecture sim of tb_da_processor is
  signal clk : std_logic := '0';
  signal rst, start : std_logic := '0';
  signal x_in : std_logic_vector(B - 1 downto 0) := (others => '0');
  signal y : acc_t;
  signal done, ready, primed : std_logic;
  signal running : boolean := true;
  signal cycle : natural := 0;
begin
  clk <= not clk after 5 ns when running;
  process (clk) begin if rising_edge(clk) then cycle <= cycle + 1; end if; end process;

  dut : entity work.da_processor
    port map (clk => clk, rst => rst, start => start, x_in => x_in, y_out => y,
              done => done, ready => ready, primed => primed);

  process
    file fv  : text open read_mode is G_VECTORS;
    file fo  : text open write_mode is G_OUT_CSV;
    variable l, lo : line;
    variable sid, prev_sid, x, yexp : integer;
    variable errs, n, n_seq : natural := 0;
    variable t0, lat, lat_min, lat_max : natural := 0;
    variable first : boolean := true;

    procedure do_reset is
    begin
      rst <= '1'; wait until rising_edge(clk); wait until rising_edge(clk); rst <= '0';
      wait until rising_edge(clk);
    end procedure;

    procedure push(constant xv : in integer; variable yv : out integer; variable cyc : out natural) is
      variable t_start : natural;
    begin
      if ready /= '1' then wait until ready = '1'; end if;
      wait until falling_edge(clk);
      x_in <= std_logic_vector(to_signed(xv, B)); start <= '1';
      t_start := cycle;
      wait until rising_edge(clk);
      wait until falling_edge(clk);
      start <= '0';
      wait until done = '1' and falling_edge(clk);
      yv := to_integer(y); cyc := cycle - t_start;
    end procedure;

    variable yv : integer;
    variable cyc : natural;
  begin
    write(lo, string'("seq_id,n,x,y_rtl,y_model,latency_cycles")); writeline(fo, lo);
    lat_min := natural'high; prev_sid := -1;
    while not endfile(fv) loop
      readline(fv, l); read(l, sid); read(l, x); read(l, yexp);
      if sid /= prev_sid then do_reset; n_seq := n_seq + 1; prev_sid := sid; end if;
      push(x, yv, cyc);
      lat_min := minimum(lat_min, cyc); lat_max := maximum(lat_max, cyc);
      if yv /= yexp then
        errs := errs + 1;
        report "MISMATCH seq=" & integer'image(sid) & " n=" & integer'image(n) & " x=" & integer'image(x) &
               " rtl=" & integer'image(yv) & " model=" & integer'image(yexp) severity error;
      end if;
      write(lo, integer'image(sid) & "," & integer'image(n) & "," & integer'image(x) & "," &
                integer'image(yv) & "," & integer'image(yexp) & "," & integer'image(cyc));
      writeline(fo, lo);
      n := n + 1;
    end loop;

    -- primed flag: false after reset, true after exactly K loads
    do_reset;
    assert primed = '0' report "primed set after reset" severity error;
    for i in 1 to K loop
      push(1, yv, cyc);
      if (i < K and primed = '1') or (i = K and primed /= '1') then
        errs := errs + 1; report "primed flag wrong after " & integer'image(i) & " loads" severity error;
      end if;
    end loop;

    -- reset in the middle of a computation: core returns to Idle, delay line cleared
    do_reset;
    push(31, yv, cyc);                                        -- taps = 31,0,0,0
    wait until falling_edge(clk);
    x_in <= std_logic_vector(to_signed(-32, B)); start <= '1';
    wait until rising_edge(clk); wait until falling_edge(clk); start <= '0';
    for i in 1 to 6 loop wait until rising_edge(clk); end loop;   -- now inside Add/ShifS
    rst <= '1'; wait until rising_edge(clk); rst <= '0'; wait until rising_edge(clk);
    if ready /= '1' then errs := errs + 1; report "not Idle after mid-computation reset" severity error; end if;
    push(31, yv, cyc);                                        -- must equal impulse y[0]
    if yv /= 31 then errs := errs + 1; report "wrong result after mid-computation reset: " & integer'image(yv) severity error; end if;

    report "SUMMARY samples=" & integer'image(n) & " sequences=" & integer'image(n_seq) &
           " latency_cycles(start->done) min=" & integer'image(lat_min) & " max=" & integer'image(lat_max);
    assert errs = 0 report "TB_FAIL tb_da_processor errors=" & integer'image(errs) severity failure;
    report "TB_PASS tb_da_processor: " & integer'image(n) & " samples bit-exact, primed flag and mid-computation reset verified";
    running <= false;
    std.env.finish;
  end process;
end architecture;
