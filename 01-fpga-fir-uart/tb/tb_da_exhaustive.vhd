-- tb_da_exhaustive.vhd -- drives the DA core with a de Bruijn sequence B(64,4) so that
-- every one of the 64^4 = 16,777,216 possible tap combinations appears exactly once in
-- the delay line; each output is compared with floor(sum A_k x_k / 32) computed in the
-- testbench from a shadow delay line. The sequence is generated on the fly with the
-- iterative Fredricksen-Kessler-Maiorana algorithm (no vector file needed).
-- G_LIMIT > 0 truncates the run (quick mode); 0 = full exhaustive run.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity tb_da_exhaustive is
  generic (G_LIMIT : natural := 0);
end entity;

architecture sim of tb_da_exhaustive is
  constant ALPHA : positive := 2**B;            -- 64 symbols
  signal clk : std_logic := '0';
  signal rst, start : std_logic := '0';
  signal x_in : std_logic_vector(B - 1 downto 0) := (others => '0');
  signal y : acc_t;
  signal done, ready, primed : std_logic;
  signal running : boolean := true;
begin
  clk <= not clk after 5 ns when running;
  dut : entity work.da_processor
    port map (clk => clk, rst => rst, start => start, x_in => x_in, y_out => y,
              done => done, ready => ready, primed => primed);

  process
    type taps_t is array (0 to K - 1) of integer;
    type word_t is array (0 to K) of natural;
    variable taps : taps_t := (others => 0);
    variable a    : word_t := (others => 0);
    variable i, j : natural;
    variable n, errs : natural := 0;
    variable stop_now : boolean := false;

    procedure push(constant sym : in natural) is
      variable xv, acc, expv : integer;
    begin
      xv := sym - ALPHA / 2;                      -- symbol 0..63 -> sample -32..31
      for t in K - 1 downto 1 loop taps(t) := taps(t - 1); end loop;
      taps(0) := xv;
      acc := 0;
      for t in 0 to K - 1 loop acc := acc + COEFS(t) * taps(t); end loop;
      expv := to_integer(shift_right(to_signed(acc, 24), B - 1));   -- floor division
      wait until falling_edge(clk);
      x_in <= std_logic_vector(to_signed(xv, B)); start <= '1';
      wait until falling_edge(clk);
      start <= '0';
      wait until done = '1' and falling_edge(clk);
      if to_integer(y) /= expv then
        errs := errs + 1;
        if errs < 10 then
          report "MISMATCH n=" & integer'image(n) & " rtl=" & integer'image(to_integer(y)) &
                 " expected=" & integer'image(expv) severity error;
        end if;
      end if;
      n := n + 1;
      if G_LIMIT /= 0 and n >= G_LIMIT then stop_now := true; end if;
    end procedure;
  begin
    rst <= '1'; wait until rising_edge(clk); wait until rising_edge(clk); rst <= '0';
    -- cyclic prefix: the FKM sequence ends with (63,63,63,63); feeding 63,63,63 first
    -- makes every cyclic window of the de Bruijn sequence appear in the delay line.
    for p in 1 to K - 1 loop push(ALPHA - 1); end loop;
    n := 0;                                       -- count only the K^... windows below
    i := 1;
    outer : loop
      if K mod i = 0 then
        for t in 1 to i loop
          push(a(t));
          exit outer when stop_now;
        end loop;
      end if;
      for t in i + 1 to K loop a(t) := a(t - i); end loop;
      i := K;
      while i > 0 and a(i) = ALPHA - 1 loop i := i - 1; end loop;
      exit outer when i = 0;
      a(i) := a(i) + 1;
    end loop;
    report "SUMMARY exhaustive samples=" & integer'image(n) & " mismatches=" & integer'image(errs);
    assert errs = 0 report "TB_FAIL tb_da_exhaustive" severity failure;
    if G_LIMIT = 0 then
      assert n = ALPHA**K report "TB_FAIL de Bruijn length " & integer'image(n) severity failure;
      report "TB_PASS tb_da_exhaustive: all 16777216 tap combinations bit-exact";
    else
      report "TB_PASS tb_da_exhaustive (quick, first " & integer'image(n) & " windows)";
    end if;
    running <= false;
    std.env.finish;
  end process;
end architecture;
