-- tb_top_level.vhd -- system-level test of the Basys3 top level
--  A. manual mode: reproduces the scenario of the original behavioural-simulation
--     screenshot (report Fig. 3): sw(15:10) = "011111" (x = 31), one btnU press,
--     expected led = 0x001F; a second press gives 0x0072 (taps 31,31).
--  B. UART mode: a host model sends 0xAA + offset-binary sample for the first 60
--     samples of the 30 Hz + 400 Hz two-tone signal and checks the 3-byte reply
--     (0x55, y[15:8], y[7:0]) against the golden model (tb/vectors/uart_two_tone.txt).
-- Generics are scaled for simulation speed: CLKS_PER_BIT = 16, debounce = 4 cycles.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;

entity tb_top_level is
  generic (G_VEC : string := "tb/vectors/uart_two_tone.txt");
end entity;

architecture sim of tb_top_level is
  constant CLK_FREQ : positive := 100_000_000;
  constant BAUD     : positive := 6_250_000;            -- 100 MHz / 6.25 MBd = 16 clocks/bit
  constant BIT_T    : time := 160 ns;
  signal clk : std_logic := '0';
  signal running : boolean := true;
  signal btnC, btnU : std_logic := '0';
  signal sw : std_logic_vector(15 downto 0) := (others => '0');
  signal led : std_logic_vector(15 downto 0);
  signal seg : std_logic_vector(6 downto 0);
  signal an : std_logic_vector(3 downto 0);
  signal dp, RsTx, pwm_out, Hsync, Vsync : std_logic;
  signal RsRx : std_logic := '1';
  signal vgaRed, vgaGreen, vgaBlue : std_logic_vector(3 downto 0);
  -- host receive FIFO
  type byte_arr_t is array (0 to 255) of std_logic_vector(7 downto 0);
  signal rx_fifo : byte_arr_t;
  signal rx_count : natural := 0;
begin
  clk <= not clk after 5 ns when running;

  dut : entity work.top_level
    generic map (G_CLK_FREQ => CLK_FREQ, G_BAUD => BAUD, G_DEBOUNCE => 4, G_REFRESH_BITS => 6)
    port map (clk => clk, btnC => btnC, btnU => btnU, sw => sw, led => led, seg => seg, dp => dp,
              an => an, RsRx => RsRx, RsTx => RsTx, pwm_out => pwm_out, Hsync => Hsync,
              Vsync => Vsync, vgaRed => vgaRed, vgaGreen => vgaGreen, vgaBlue => vgaBlue);

  -- host-side UART receiver (independent model: samples mid-bit)
  host_rx : process
    variable b : std_logic_vector(7 downto 0);
  begin
    wait until falling_edge(RsTx);
    wait for BIT_T / 2;
    if RsTx = '0' then
      for i in 0 to 7 loop wait for BIT_T; b(i) := RsTx; end loop;
      wait for BIT_T;
      assert RsTx = '1' report "TB_FAIL host saw bad stop bit" severity failure;
      rx_fifo(rx_count mod 256) <= b;
      rx_count <= rx_count + 1;
    end if;
  end process;

  stim : process
    file vf : text;
    variable l : line;
    variable bsent, yexp, yrx : integer;
    variable errs, n : natural := 0;
    variable base : natural;
    variable hi_b, lo_b : std_logic_vector(7 downto 0);
    variable y16 : std_logic_vector(15 downto 0);
    variable f_ok : file_open_status;

    procedure host_send(constant v : in natural) is
      variable bv : std_logic_vector(7 downto 0) := std_logic_vector(to_unsigned(v, 8));
    begin
      RsRx <= '0'; wait for BIT_T;
      for i in 0 to 7 loop RsRx <= bv(i); wait for BIT_T; end loop;
      RsRx <= '1'; wait for BIT_T;
    end procedure;

    procedure press_btnU is
    begin
      btnU <= '1'; wait for 200 ns; btnU <= '0'; wait for 400 ns;
    end procedure;

    procedure do_reset is
    begin
      btnC <= '1'; wait for 100 ns; btnC <= '0'; wait for 100 ns;
    end procedure;
  begin
    do_reset;
    -- A. manual mode (sw(0) = '0')
    sw <= x"7C00";                                   -- sw(15:10) = 011111 -> x = +31
    wait for 100 ns;
    press_btnU;
    report "CHECK Fig3 scenario: led=" & to_hstring(led) & " (expected 001F)";
    if led /= x"001F" then errs := errs + 1; report "manual press 1 wrong" severity error; end if;
    -- original screenshot also shows an = 1110 (digit 0) with seg = 0001110 (glyph F)
    if an /= "1110" then wait until an = "1110"; end if;
    wait until falling_edge(clk);
    report "CHECK Fig3 seven-segment: an=" & to_string(an) & " seg=" & to_string(seg) & " (expected 1110 / 0001110)";
    if seg /= "0001110" then errs := errs + 1; report "seven-segment digit 0 wrong" severity error; end if;
    press_btnU;
    report "CHECK second press: led=" & to_hstring(led) & " (expected 0072)";
    if led /= x"0072" then errs := errs + 1; report "manual press 2 wrong" severity error; end if;

    -- B. UART mode, fresh delay line
    do_reset;
    sw <= x"0001";
    wait for 200 ns;
    file_open(f_ok, vf, G_VEC, read_mode);
    assert f_ok = open_ok report "TB_FAIL cannot open " & G_VEC severity failure;
    while not endfile(vf) loop
      readline(vf, l); read(l, bsent); read(l, yexp);
      base := rx_count;
      host_send(16#AA#);
      host_send(bsent);
      wait until rx_count = base + 3 for 100 us;
      if rx_count /= base + 3 then
        errs := errs + 1; report "timeout waiting for reply, sample " & integer'image(n) severity error;
        exit;
      end if;
      hi_b := rx_fifo((base + 1) mod 256); lo_b := rx_fifo((base + 2) mod 256);
      y16 := hi_b & lo_b;
      yrx := to_integer(signed(y16));
      if rx_fifo(base mod 256) /= x"55" or yrx /= yexp then
        errs := errs + 1;
        report "UART mismatch n=" & integer'image(n) & " got=" & integer'image(yrx) &
               " exp=" & integer'image(yexp) severity error;
      end if;
      n := n + 1;
    end loop;
    file_close(vf);
    report "SUMMARY uart samples=" & integer'image(n) & " errors=" & integer'image(errs) &
           " last led=" & to_hstring(led);
    assert errs = 0 report "TB_FAIL tb_top_level" severity failure;
    report "TB_PASS tb_top_level: Fig3 scenario (led=001F, seg=0001110) and " & integer'image(n) & " UART round trips bit-exact";
    running <= false;
    std.env.finish;
  end process;
end architecture;
