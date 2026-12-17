-- =============================================================================
-- button_cond.vhd  --  synchroniser + debounce + rising-edge pulse
-- Added to the original design: the
-- report's manual mode triggers "one computation per press", which requires a
-- clean single pulse per mechanical press.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;

entity button_cond is
  generic (STABLE_CYCLES : positive := 1_000_000);   -- 10 ms at 100 MHz
  port (
    clk   : in  std_logic;
    btn   : in  std_logic;
    level : out std_logic;               -- debounced level
    pulse : out std_logic);              -- one-cycle pulse on press
end entity button_cond;

architecture rtl of button_cond is
  signal s1, s2, stable, prev : std_logic := '0';
  signal cnt : natural range 0 to STABLE_CYCLES := 0;
begin
  process (clk)
  begin
    if rising_edge(clk) then
      s1 <= btn; s2 <= s1;
      if s2 /= stable then
        if cnt = STABLE_CYCLES - 1 then
          stable <= s2; cnt <= 0;
        else
          cnt <= cnt + 1;
        end if;
      else
        cnt <= 0;
      end if;
      prev <= stable;
    end if;
  end process;
  level <= stable;
  pulse <= stable and not prev;
end architecture rtl;
