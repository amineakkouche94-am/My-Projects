-- =============================================================================
-- shift_reg_array.vhd  --  K-deep sample delay line built from shift_register
-- Design reference: no listing in the report; behaviour from section 4.2.
-- One load pulse = one new sample: tap0 <- x_in, tap k <- tap k-1.
-- 'primed' rises after K loads (the report's zn flag, see design-decisions.md).
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use work.filter_pkg.all;

entity shift_reg_array is
  port (
    clk      : in  std_logic;
    rst      : in  std_logic;
    load     : in  std_logic;
    shift    : in  std_logic;
    x_in     : in  std_logic_vector(B - 1 downto 0);
    lut_addr : out std_logic_vector(K - 1 downto 0);    -- bit k = current bit of tap k
    primed   : out std_logic);
end entity shift_reg_array;

architecture rtl of shift_reg_array is
  type tap_bus_t is array (0 to K - 1) of std_logic_vector(B - 1 downto 0);
  signal tap_in, tap_out : tap_bus_t;
  signal load_count      : natural range 0 to K := 0;
begin
  tap_in(0) <= x_in;
  chain : for i in 1 to K - 1 generate
    tap_in(i) <= tap_out(i - 1);
  end generate chain;

  taps : for i in 0 to K - 1 generate
    u_tap : entity work.shift_register
      generic map (W => B)
      port map (clk => clk, rst => rst, load => load, shift => shift,
                data_in => tap_in(i), data_out => tap_out(i), bit_out => lut_addr(i));
  end generate taps;

  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        load_count <= 0;
      elsif load = '1' and load_count < K then
        load_count <= load_count + 1;
      end if;
    end if;
  end process;
  primed <= '1' when load_count = K else '0';
end architecture rtl;
