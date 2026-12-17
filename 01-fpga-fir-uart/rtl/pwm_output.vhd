-- =============================================================================
-- pwm_output.vhd  --  8-bit PWM generator for analogue output via RC filter
-- Design reference: report Appendix A.
-- f_pwm = CLK_FREQ / (PRESCALE * 256); default 100 MHz/(4*256) = 97.66 kHz.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity pwm_output is
  generic (PRESCALE : positive := 4);
  port (
    clk  : in  std_logic;
    rst  : in  std_logic;
    duty : in  unsigned(7 downto 0);   -- 0 = always low, 255 = high 255/256 of period
    pwm  : out std_logic);
end entity pwm_output;

architecture rtl of pwm_output is
  signal pre : natural range 0 to PRESCALE - 1 := 0;
  signal cnt : unsigned(7 downto 0) := (others => '0');
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        pre <= 0; cnt <= (others => '0');
      elsif pre = PRESCALE - 1 then
        pre <= 0; cnt <= cnt + 1;
      else
        pre <= pre + 1;
      end if;
    end if;
  end process;
  pwm <= '1' when cnt < duty else '0';
end architecture rtl;
