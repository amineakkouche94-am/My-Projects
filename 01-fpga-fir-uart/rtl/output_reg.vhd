-- =============================================================================
-- output_reg.vhd  --  captures the final accumulator value, one-cycle done
-- Design reference: report section 4.2.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use work.filter_pkg.all;

entity output_reg is
  port (
    clk   : in  std_logic;
    rst   : in  std_logic;
    dsp   : in  std_logic;
    s_in  : in  acc_t;
    y_out : out acc_t;
    done  : out std_logic);
end entity output_reg;

architecture rtl of output_reg is
  signal y : acc_t := (others => '0');
  signal d : std_logic := '0';
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        y <= (others => '0');
        d <= '0';
      else
        d <= dsp;
        if dsp = '1' then
          y <= s_in;
        end if;
      end if;
    end if;
  end process;
  y_out <= y;
  done  <= d;
end architecture rtl;
