-- =============================================================================
-- seven_seg.vhd  --  4-digit multiplexed hexadecimal display (Basys3, active low)
-- Design reference: report Appendix A.
-- seg(0..6) = segments a..g (CA..CG), an(3..0) = digit anodes, both active low.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity seven_seg is
  generic (REFRESH_BITS : positive := 18);   -- 100 MHz / 2^18 ~ 381 Hz full refresh
  port (
    clk   : in  std_logic;
    rst   : in  std_logic;
    value : in  std_logic_vector(15 downto 0);
    seg   : out std_logic_vector(6 downto 0);
    an    : out std_logic_vector(3 downto 0));
end entity seven_seg;

architecture rtl of seven_seg is
  signal refresh : unsigned(REFRESH_BITS - 1 downto 0) := (others => '0');
  signal digit   : std_logic_vector(3 downto 0);
  signal sel     : unsigned(1 downto 0);

  function hex_to_seg(d : std_logic_vector(3 downto 0)) return std_logic_vector is
    variable s : std_logic_vector(6 downto 0);   -- gfedcba, '1' = segment on
  begin
    case d is
      when x"0" => s := "0111111"; when x"1" => s := "0000110";
      when x"2" => s := "1011011"; when x"3" => s := "1001111";
      when x"4" => s := "1100110"; when x"5" => s := "1101101";
      when x"6" => s := "1111101"; when x"7" => s := "0000111";
      when x"8" => s := "1111111"; when x"9" => s := "1101111";
      when x"A" => s := "1110111"; when x"B" => s := "1111100";
      when x"C" => s := "0111001"; when x"D" => s := "1011110";
      when x"E" => s := "1111001"; when others => s := "1110001";   -- F
    end case;
    return not s;                                  -- active low
  end function;
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then refresh <= (others => '0'); else refresh <= refresh + 1; end if;
    end if;
  end process;
  sel <= refresh(REFRESH_BITS - 1 downto REFRESH_BITS - 2);
  with sel select digit <=
    value(3 downto 0)   when "00",
    value(7 downto 4)   when "01",
    value(11 downto 8)  when "10",
    value(15 downto 12) when others;
  with sel select an <=
    "1110" when "00", "1101" when "01", "1011" when "10", "0111" when others;
  seg <= hex_to_seg(digit);
end architecture rtl;
