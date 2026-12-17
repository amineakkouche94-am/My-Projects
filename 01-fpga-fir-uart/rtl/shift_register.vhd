-- =============================================================================
-- shift_register.vhd  --  one B-bit tap: parallel copy + bit-serial copy
-- Behaviour follows Listing 2 of the project report:
-- on load both copies take data_in; on shift the serial copy shifts right
-- arithmetically (MSB replicated) so that after B-1 shifts bit_out = sign bit.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use work.filter_pkg.all;

entity shift_register is
  generic (W : positive := B);
  port (
    clk      : in  std_logic;
    rst      : in  std_logic;
    load     : in  std_logic;
    shift    : in  std_logic;
    data_in  : in  std_logic_vector(W - 1 downto 0);
    data_out : out std_logic_vector(W - 1 downto 0);
    bit_out  : out std_logic);           -- current LSB drives one LUT address bit
end entity shift_register;

architecture rtl of shift_register is
  signal par_reg : std_logic_vector(W - 1 downto 0) := (others => '0');
  signal ser_reg : std_logic_vector(W - 1 downto 0) := (others => '0');
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        par_reg <= (others => '0');
        ser_reg <= (others => '0');
      elsif load = '1' then
        par_reg <= data_in;
        ser_reg <= data_in;
      elsif shift = '1' then
        ser_reg <= ser_reg(W - 1) & ser_reg(W - 1 downto 1);   -- arithmetic right shift
      end if;
    end if;
  end process;
  data_out <= par_reg;
  bit_out  <= ser_reg(0);
end architecture rtl;
