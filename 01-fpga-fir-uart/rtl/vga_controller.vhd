-- =============================================================================
-- vga_controller.vhd  --  640x480 @ 60 Hz timing + minimal oscilloscope trace
-- Design reference: report section 4.4: "real-time waveform oscilloscope";
-- no listing. Timing: 800 x 525 pixel clocks at 25 MHz (pix_ce), sync pulses
-- active low (h: 640+16 front porch, 96 sync, 48 back porch; v: 480+10, 2, 33).
-- The last 160 filter outputs are stored in a small circular buffer; each one
-- is drawn as a 4-pixel-wide green dot at row 240 - y/2 (y in [-148, 144]).
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity vga_controller is
  port (
    clk       : in  std_logic;
    rst       : in  std_logic;
    pix_ce    : in  std_logic;
    new_y     : in  std_logic;           -- pulse when a new output sample is ready
    y_in      : in  acc_t;
    hsync     : out std_logic;
    vsync     : out std_logic;
    red       : out std_logic_vector(3 downto 0);
    green     : out std_logic_vector(3 downto 0);
    blue      : out std_logic_vector(3 downto 0));
end entity vga_controller;

architecture rtl of vga_controller is
  constant H_VIS : natural := 640; constant H_FP : natural := 16;
  constant H_SY  : natural := 96;  constant H_BP : natural := 48;
  constant V_VIS : natural := 480; constant V_FP : natural := 10;
  constant V_SY  : natural := 2;   constant V_BP : natural := 33;
  constant H_TOT : natural := H_VIS + H_FP + H_SY + H_BP;   -- 800
  constant V_TOT : natural := V_VIS + V_FP + V_SY + V_BP;   -- 525
  constant NBUF  : natural := 160;

  type buf_t is array (0 to NBUF - 1) of signed(8 downto 0);
  signal buf    : buf_t := (others => (others => '0'));
  signal wr_ptr : natural range 0 to NBUF - 1 := 0;
  signal hc     : natural range 0 to H_TOT - 1 := 0;
  signal vc     : natural range 0 to V_TOT - 1 := 0;
  signal hs, vs : std_logic := '1';
  signal r, g, b : std_logic_vector(3 downto 0) := (others => '0');
begin
  -- sample buffer write (100 MHz domain, independent of pixel enable)
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        wr_ptr <= 0;
      elsif new_y = '1' then
        buf(wr_ptr) <= resize(y_in, 9);
        if wr_ptr = NBUF - 1 then wr_ptr <= 0; else wr_ptr <= wr_ptr + 1; end if;
      end if;
    end if;
  end process;

  -- raster counters, syncs and pixel colour (registered, advanced by pix_ce)
  process (clk)
    variable idx  : natural range 0 to 2 * NBUF;
    variable row  : integer;
  begin
    if rising_edge(clk) then
      if rst = '1' then
        hc <= 0; vc <= 0; hs <= '1'; vs <= '1';
        r <= (others => '0'); g <= (others => '0'); b <= (others => '0');
      elsif pix_ce = '1' then
        if hc = H_TOT - 1 then
          hc <= 0;
          if vc = V_TOT - 1 then vc <= 0; else vc <= vc + 1; end if;
        else
          hc <= hc + 1;
        end if;
        if hc >= H_VIS + H_FP and hc < H_VIS + H_FP + H_SY then hs <= '0'; else hs <= '1'; end if;
        if vc >= V_VIS + V_FP and vc < V_VIS + V_FP + V_SY then vs <= '0'; else vs <= '1'; end if;
        if hc < H_VIS and vc < V_VIS then
          idx := wr_ptr + hc / 4;                         -- oldest sample on the left
          if idx >= NBUF then idx := idx - NBUF; end if;
          row := 240 - to_integer(shift_right(buf(idx), 1));
          if vc = row then
            r <= x"2"; g <= x"F"; b <= x"4";              -- trace
          elsif vc = 240 then
            r <= x"6"; g <= x"6"; b <= x"6";              -- zero axis
          else
            r <= x"0"; g <= x"0"; b <= x"1";
          end if;
        else
          r <= (others => '0'); g <= (others => '0'); b <= (others => '0');   -- blanking
        end if;
      end if;
    end if;
  end process;
  hsync <= hs; vsync <= vs; red <= r; green <= g; blue <= b;
end architecture rtl;
