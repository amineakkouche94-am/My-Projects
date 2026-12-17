-- =============================================================================
-- clock_div.vhd  --  divide-by-4 pixel-clock ENABLE (25 MHz from 100 MHz)
-- The report lists a "÷4 clock divider for VGA pixel
-- clock". This edition produces a one-cycle clock enable instead of a derived
-- clock (DD-06): everything stays in the 100 MHz domain, avoiding a generated
-- clock and the associated clock-domain crossing.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity clock_div is
  generic (DIV : positive := 4);
  port (
    clk : in  std_logic;
    rst : in  std_logic;
    ce  : out std_logic);
end entity clock_div;

architecture rtl of clock_div is
  signal cnt : natural range 0 to DIV - 1 := 0;
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        cnt <= 0;
      elsif cnt = DIV - 1 then
        cnt <= 0;
      else
        cnt <= cnt + 1;
      end if;
    end if;
  end process;
  ce <= '1' when cnt = DIV - 1 else '0';
end architecture rtl;
