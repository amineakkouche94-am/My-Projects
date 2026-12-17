/*
 * tcu_protocol.h -- UART text protocol of the Thermal Control Unit (portable C11).
 *
 * Host -> unit: one ASCII command per line, terminated by LF (CR ignored), at most
 * TCU_LINE_MAX - 1 characters. Keywords are case-insensitive:
 *     START | STOP | RESET | STATUS | SP <value>
 * <value> is a decimal number with an optional sign, 1..3 integer digits and an optional
 * fraction of 1..2 digits ("SP 45", "SP 47.5", "SP 52.25"). Range is checked by tcu_step().
 *
 * Unit -> host: NMEA-0183-style frames "$<payload>*<XX>\r\n" where XX is the XOR of all bytes
 * between '$' and '*' in two upper-case hexadecimal digits. Payload fields are comma-separated:
 *     TCU,<t_ms>,<state>,<T_raw degC>,<T_filt degC>,<setpoint degC>,<duty %>,<latched hex>,<active hex>
 *     EVT,<t_ms>,<kind>,<arg1>[,<arg2>]
 * Numbers are produced from integers (no printf, no floating-point formatting library):
 * temperatures with 2 decimals, duty with 1 decimal, rounding half away from zero.
 */
#ifndef TCU_PROTOCOL_H
#define TCU_PROTOCOL_H

#include "tcu.h"

#ifdef __cplusplus
extern "C" {
#endif

#define TCU_LINE_MAX  32u /* receive buffer, including room for the terminator */
#define TCU_FRAME_MAX 96u /* longest frame produced, including "\r\n" and NUL  */

typedef enum {
    TCU_PARSE_OK = 0,
    TCU_PARSE_EMPTY,   /* blank line: ignored by the caller        */
    TCU_PARSE_UNKNOWN, /* first word is not a command              */
    TCU_PARSE_SYNTAX   /* known command, malformed or extra fields */
} tcu_parse_status_t;

typedef enum {
    TCU_LINE_NONE = 0, /* byte stored, line not complete                         */
    TCU_LINE_READY,    /* complete line available in *line / *len                */
    TCU_LINE_OVERFLOW  /* a line longer than TCU_LINE_MAX - 1 was discarded     */
} tcu_line_status_t;

typedef struct {
    char buf[TCU_LINE_MAX];
    uint8_t len;
    bool overflow;
} tcu_linebuf_t;

void tcu_linebuf_init(tcu_linebuf_t *lb);
/* Feed one received byte. On TCU_LINE_READY, *line points to the NUL-terminated line inside lb
 * (valid until the next call) and *len is its length without terminator. */
tcu_line_status_t tcu_linebuf_push(tcu_linebuf_t *lb, char c, const char **line, size_t *len);

tcu_parse_status_t tcu_parse_command(const char *line, size_t len, tcu_command_t *cmd);
const char *tcu_command_name(tcu_cmd_type_t type);
const char *tcu_cmd_result_name(tcu_cmd_result_t result);

uint8_t tcu_checksum(const char *payload, size_t len);
/* Wrap payload[0..len) as "$payload*XX\r\n" into buf. Returns the frame length, or 0 if it does not fit. */
size_t tcu_frame(char *buf, size_t cap, const char *payload, size_t len);
/* Format a decimal fixed-point number (decimals 0..3). Returns characters written, 0 if no room. */
size_t tcu_format_fixed(char *buf, size_t cap, float value, unsigned decimals);
size_t tcu_format_u32(char *buf, size_t cap, uint32_t value);

size_t tcu_format_telemetry(char *buf, size_t cap, uint32_t t_ms, const tcu_outputs_t *out);
/* "$EVT,<t_ms>,<kind>,<arg1>[,<arg2>]*XX\r\n"; arg2 may be NULL. */
size_t tcu_format_event(char *buf, size_t cap, uint32_t t_ms, const char *kind, const char *arg1, const char *arg2);

#ifdef __cplusplus
}
#endif
#endif /* TCU_PROTOCOL_H */
