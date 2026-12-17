-- =============================================================================
-- control_unit.vhd  --  7-state FSM sequencing the DA datapath
-- State names and output assignments follow Listing 4
-- and the state table of the project report (Idle, Fill, ChrgX, ChrgSp, Add,
-- ShifS, Stop). Deviation (documented in docs/design-decisions.md, DD-04):
-- Fill lasts exactly one clock (one delay-line shift per new sample); the
-- report's "stay in Fill until zn=1" would load K copies of the same sample
-- and contradict the report's own impulse response.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;

entity control_unit is
  port (
    clk    : in  std_logic;
    rst    : in  std_logic;
    start  : in  std_logic;
    zm     : in  std_logic;            -- all bit planes processed (bit counter = B-1)
    ready  : out std_logic;
    load   : out std_logic;            -- LR   : load new sample into delay line
    init_s : out std_logic;            -- clear accumulator, clear bit counter
    add_en : out std_logic;
    sub_en : out std_logic;
    shift  : out std_logic;            -- advance bit plane in the serial registers
    shr    : out std_logic;            -- accumulator arithmetic right shift
    dsp    : out std_logic);           -- latch result
end entity control_unit;

architecture rtl of control_unit is
  type state_t is (Idle, Fill, ChrgX, ChrgSp, Add, ShifS, Stop);
  signal state, next_state : state_t := Idle;
begin
  process (clk)
  begin
    if rising_edge(clk) then
      if rst = '1' then
        state <= Idle;
      else
        state <= next_state;
      end if;
    end if;
  end process;

  process (all)
  begin
    -- defaults: every control signal inactive
    ready <= '0'; load <= '0'; init_s <= '0'; add_en <= '0';
    sub_en <= '0'; shift <= '0'; shr <= '0'; dsp <= '0';
    next_state <= state;
    case state is
      when Idle =>
        ready <= '1';
        if start = '1' then
          next_state <= Fill;
        end if;
      when Fill =>
        load <= '1';
        next_state <= ChrgX;
      when ChrgX =>
        init_s <= '1';
        next_state <= ChrgSp;
      when ChrgSp =>                    -- one cycle for the LUT address to settle
        next_state <= Add;
      when Add =>
        if zm = '1' then
          sub_en <= '1';
          next_state <= Stop;
        else
          add_en <= '1';
          shift  <= '1';
          next_state <= ShifS;
        end if;
      when ShifS =>
        shr <= '1';
        next_state <= Add;
      when Stop =>
        dsp <= '1';
        next_state <= Idle;
    end case;
  end process;
end architecture rtl;
