-- =============================================================================
-- top_level.vhd  --  Basys3 system integration
-- Design reference: report section 4.4 interface table.
--   sw(0)       mode: '0' manual (sw[15:10] + btnU), '1' UART streaming
--   sw(15:10)   6-bit two's-complement sample in manual mode
--   btnC        synchronous reset;  btnU  manual "compute" button
--   led(15:0)   lower 16 bits of the filter output
--   seg/an/dp   output in hexadecimal on the 4-digit display
--   RsRx/RsTx   UART 115200 8N1 (packet protocol in uart_controller)
--   pwm_out     8-bit PWM of (y/2 + 128) on Pmod JA1
--   VGA         640x480 trace of the last 160 outputs
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity top_level is
  generic (
    G_CLK_FREQ      : positive := CLK_FREQ;
    G_BAUD          : positive := BAUD_RATE;
    G_DEBOUNCE      : positive := 1_000_000;
    G_REFRESH_BITS  : positive := 18);
  port (
    clk      : in  std_logic;
    btnC     : in  std_logic;
    btnU     : in  std_logic;
    sw       : in  std_logic_vector(15 downto 0);
    led      : out std_logic_vector(15 downto 0);
    seg      : out std_logic_vector(6 downto 0);
    dp       : out std_logic;
    an       : out std_logic_vector(3 downto 0);
    RsRx     : in  std_logic;
    RsTx     : out std_logic;
    pwm_out  : out std_logic;
    Hsync    : out std_logic;
    Vsync    : out std_logic;
    vgaRed   : out std_logic_vector(3 downto 0);
    vgaGreen : out std_logic_vector(3 downto 0);
    vgaBlue  : out std_logic_vector(3 downto 0));
end entity top_level;

architecture rtl of top_level is
  constant CPB : positive := G_CLK_FREQ / G_BAUD;
  signal rst_meta, rst      : std_logic := '1';
  signal man_pulse          : std_logic;
  signal mode_uart          : std_logic;
  signal da_start, da_done, da_ready, da_primed : std_logic;
  signal da_x               : std_logic_vector(B - 1 downto 0);
  signal da_y, y_hold       : acc_t := (others => '0');
  signal rx_data, tx_data   : std_logic_vector(7 downto 0);
  signal rx_valid, frame_err, tx_start, tx_busy, tx_done : std_logic;
  signal uc_start           : std_logic;
  signal uc_x               : std_logic_vector(B - 1 downto 0);
  signal pix_ce             : std_logic;
  signal duty               : unsigned(7 downto 0);
begin
  -- reset synchroniser (btnC is asynchronous to clk)
  process (clk)
  begin
    if rising_edge(clk) then
      rst_meta <= btnC;
      rst      <= rst_meta;
    end if;
  end process;

  u_btn : entity work.button_cond
    generic map (STABLE_CYCLES => G_DEBOUNCE)
    port map (clk => clk, btn => btnU, level => open, pulse => man_pulse);

  mode_uart <= sw(0);

  -- start/sample multiplexer between manual entry and the UART controller
  da_start <= uc_start when mode_uart = '1' else man_pulse;
  da_x     <= uc_x     when mode_uart = '1' else sw(15 downto 10);

  u_da : entity work.da_processor
    port map (clk => clk, rst => rst, start => da_start, x_in => da_x,
              y_out => da_y, done => da_done, ready => da_ready, primed => da_primed);

  u_rx : entity work.uart_rx
    generic map (CLKS_PER_BIT => CPB)
    port map (clk => clk, rst => rst, rx => RsRx, rx_data => rx_data,
              rx_valid => rx_valid, frame_err => frame_err);

  u_tx : entity work.uart_tx
    generic map (CLKS_PER_BIT => CPB)
    port map (clk => clk, rst => rst, tx_start => tx_start, tx_data => tx_data,
              tx => RsTx, tx_busy => tx_busy, tx_done => tx_done);

  u_uc : entity work.uart_controller
    port map (clk => clk, rst => rst or not mode_uart,
              rx_data => rx_data, rx_valid => rx_valid,
              tx_busy => tx_busy, tx_done => tx_done, tx_start => tx_start, tx_data => tx_data,
              da_ready => da_ready, da_done => da_done, da_y => da_y,
              da_start => uc_start, da_x => uc_x, busy => open);

  -- hold the last result for the slow displays
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        y_hold <= (others => '0');
      elsif da_done = '1' then
        y_hold <= da_y;
      end if;
    end if;
  end process;

  led <= std_logic_vector(y_hold(15 downto 0));
  dp  <= '1';                                     -- decimal point off (active low)

  u_seg : entity work.seven_seg
    generic map (REFRESH_BITS => G_REFRESH_BITS)
    port map (clk => clk, rst => rst, value => std_logic_vector(y_hold(15 downto 0)), seg => seg, an => an);

  -- PWM duty = y/2 + 128 (y in [-148, 144] -> duty in [54, 200])
  duty <= unsigned(std_logic_vector(resize(shift_right(y_hold, 1), 8) + to_signed(-128, 8)));
  u_pwm : entity work.pwm_output
    port map (clk => clk, rst => rst, duty => duty, pwm => pwm_out);

  u_cdiv : entity work.clock_div
    generic map (DIV => 4)
    port map (clk => clk, rst => rst, ce => pix_ce);

  u_vga : entity work.vga_controller
    port map (clk => clk, rst => rst, pix_ce => pix_ce, new_y => da_done, y_in => da_y,
              hsync => Hsync, vsync => Vsync, red => vgaRed, green => vgaGreen, blue => vgaBlue);
end architecture rtl;
