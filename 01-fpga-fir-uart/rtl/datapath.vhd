-- =============================================================================
-- datapath.vhd  --  structural assembly: delay line, DA LUT, accumulator,
--                   bit-plane counter and output register
-- Design reference: report section 4.1 block diagram.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity datapath is
  port (
    clk    : in  std_logic;
    rst    : in  std_logic;
    x_in   : in  std_logic_vector(B - 1 downto 0);
    load   : in  std_logic;
    init_s : in  std_logic;
    add_en : in  std_logic;
    sub_en : in  std_logic;
    shift  : in  std_logic;
    shr    : in  std_logic;
    dsp    : in  std_logic;
    zm     : out std_logic;
    primed : out std_logic;
    y_out  : out acc_t;
    done   : out std_logic);
end entity datapath;

architecture rtl of datapath is
  signal lut_addr : std_logic_vector(K - 1 downto 0);
  signal sp       : acc_t;
  signal s        : acc_t;
  signal bit_cnt  : natural range 0 to B - 1 := 0;
begin
  u_sra : entity work.shift_reg_array
    port map (clk => clk, rst => rst, load => load, shift => shift,
              x_in => x_in, lut_addr => lut_addr, primed => primed);

  u_lut : entity work.lut_da
    port map (addr => lut_addr, sp_out => sp);

  u_acc : entity work.adder_acc
    port map (clk => clk, rst => rst, init_s => init_s, add_en => add_en,
              sub_en => sub_en, shr => shr, sp_in => sp, s_out => s);

  u_out : entity work.output_reg
    port map (clk => clk, rst => rst, dsp => dsp, s_in => s, y_out => y_out, done => done);

  -- bit-plane counter: cleared with the accumulator, advanced on each SHR
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' or init_s = '1' then
        bit_cnt <= 0;
      elsif shr = '1' and bit_cnt < B - 1 then
        bit_cnt <= bit_cnt + 1;
      end if;
    end if;
  end process;
  zm <= '1' when bit_cnt = B - 1 else '0';
end architecture rtl;
