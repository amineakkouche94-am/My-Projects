-- =============================================================================
-- da_processor.vhd  --  DA FIR core = datapath + control unit
-- Input x_in is a B-bit two's-complement sample.
-- Output y_out = floor(sum A_k x[n-k] / 2^(B-1)), valid when done = '1'.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use work.filter_pkg.all;

entity da_processor is
  port (
    clk    : in  std_logic;
    rst    : in  std_logic;
    start  : in  std_logic;
    x_in   : in  std_logic_vector(B - 1 downto 0);
    y_out  : out acc_t;
    done   : out std_logic;
    ready  : out std_logic;
    primed : out std_logic);
end entity da_processor;

architecture rtl of da_processor is
  signal load, init_s, add_en, sub_en, shift, shr, dsp, zm : std_logic;
begin
  u_cu : entity work.control_unit
    port map (clk => clk, rst => rst, start => start, zm => zm, ready => ready,
              load => load, init_s => init_s, add_en => add_en, sub_en => sub_en,
              shift => shift, shr => shr, dsp => dsp);

  u_dp : entity work.datapath
    port map (clk => clk, rst => rst, x_in => x_in, load => load, init_s => init_s,
              add_en => add_en, sub_en => sub_en, shift => shift, shr => shr,
              dsp => dsp, zm => zm, primed => primed, y_out => y_out, done => done);
end architecture rtl;
