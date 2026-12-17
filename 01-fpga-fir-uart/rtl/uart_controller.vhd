-- =============================================================================
-- uart_controller.vhd  --  packet protocol between host PC and the DA core
-- Protocol from report section 5.5 / Listing 5:
--   host -> FPGA : 0xAA (header), then one byte with the sample in bits [5:0]
--   FPGA -> host : 0x55 (ack), y[15:8], y[7:0]
-- Sample coding (DD-01): the original host script sends offset binary
-- (x + 32); the controller inverts bit 5 to obtain two's complement.
-- Bytes other than 0xAA while waiting for a header are ignored.
-- =============================================================================
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use work.filter_pkg.all;

entity uart_controller is
  port (
    clk      : in  std_logic;
    rst      : in  std_logic;
    -- UART receiver side
    rx_data  : in  std_logic_vector(7 downto 0);
    rx_valid : in  std_logic;
    -- UART transmitter side
    tx_busy  : in  std_logic;
    tx_done  : in  std_logic;
    tx_start : out std_logic;
    tx_data  : out std_logic_vector(7 downto 0);
    -- DA core side
    da_ready : in  std_logic;
    da_done  : in  std_logic;
    da_y     : in  acc_t;
    da_start : out std_logic;
    da_x     : out std_logic_vector(B - 1 downto 0);
    -- status
    busy     : out std_logic);
end entity uart_controller;

architecture rtl of uart_controller is
  type state_t is (WaitHdr, WaitData, StartDA, WaitDA, SendAck, SendHi, SendLo, WaitTx);
  signal state, after_tx : state_t := WaitHdr;
  signal sample  : std_logic_vector(B - 1 downto 0) := (others => '0');
  signal y_latch : acc_t := (others => '0');
begin
  process (clk)
  begin
    if rising_edge(clk) then
      tx_start <= '0';
      da_start <= '0';
      if rst = '1' then
        state <= WaitHdr; after_tx <= WaitHdr;
      else
        case state is
          when WaitHdr =>
            if rx_valid = '1' and rx_data = x"AA" then
              state <= WaitData;
            end if;
          when WaitData =>
            if rx_valid = '1' then
              sample <= (rx_data(5) xor '1') & rx_data(4 downto 0);   -- offset -> two's complement
              state  <= StartDA;
            end if;
          when StartDA =>
            if da_ready = '1' then
              da_start <= '1';
              state    <= WaitDA;
            end if;
          when WaitDA =>
            if da_done = '1' then
              y_latch <= da_y;
              state   <= SendAck;
            end if;
          when SendAck =>
            if tx_busy = '0' then
              tx_data <= x"55"; tx_start <= '1'; after_tx <= SendHi; state <= WaitTx;
            end if;
          when SendHi =>
            if tx_busy = '0' then
              tx_data <= std_logic_vector(y_latch(15 downto 8)); tx_start <= '1';
              after_tx <= SendLo; state <= WaitTx;
            end if;
          when SendLo =>
            if tx_busy = '0' then
              tx_data <= std_logic_vector(y_latch(7 downto 0)); tx_start <= '1';
              after_tx <= WaitHdr; state <= WaitTx;
            end if;
          when WaitTx =>
            if tx_done = '1' then
              state <= after_tx;
            end if;
        end case;
      end if;
    end if;
  end process;
  da_x <= sample;
  busy <= '0' when state = WaitHdr else '1';
end architecture rtl;
