/* tcu_protocol.c -- line assembly, command parser, checksum and frame formatting (no printf/scanf). */
#include <math.h>

#include "tcu_protocol.h"

/* ---- receive side ------------------------------------------------------------------------------ */
void tcu_linebuf_init(tcu_linebuf_t *lb)
{
    lb->len = 0u;
    lb->overflow = false;
    lb->buf[0] = '\0';
}

tcu_line_status_t tcu_linebuf_push(tcu_linebuf_t *lb, char c, const char **line, size_t *len)
{
    if (c == '\r') {
        return TCU_LINE_NONE;
    }
    if (c == '\n') {
        if (lb->overflow) {
            tcu_linebuf_init(lb);
            return TCU_LINE_OVERFLOW;
        }
        lb->buf[lb->len] = '\0';
        *line = lb->buf;
        *len = lb->len;
        lb->len = 0u; /* the caller reads the line before pushing the next byte */
        return TCU_LINE_READY;
    }
    if (lb->len >= TCU_LINE_MAX - 1u) {
        lb->overflow = true; /* keep discarding until the end of the line */
        return TCU_LINE_NONE;
    }
    lb->buf[lb->len] = c;
    lb->len++;
    return TCU_LINE_NONE;
}

/* c equals the upper-case keyword character, ignoring the case of c (ASCII only). */
static bool char_equals_ci(char c, char upper)
{
    return c == upper || (upper >= 'A' && upper <= 'Z' && (int)c == (int)upper + ('a' - 'A'));
}

static bool is_digit(char c)
{
    return c >= '0' && c <= '9';
}

/* Case-insensitive comparison of line[0..n) with an upper-case keyword. */
static bool word_equals(const char *s, size_t n, const char *keyword)
{
    size_t i = 0u;
    for (; i < n; i++) {
        if (keyword[i] == '\0' || !char_equals_ci(s[i], keyword[i])) {
            return false;
        }
    }
    return keyword[i] == '\0';
}

/* [+-]d{1,3}(.d{1,2})? over s[0..n) -> value. Returns false on any other text. */
static bool parse_decimal(const char *s, size_t n, float *value)
{
    size_t i = 0u;
    bool negative = false;
    int32_t int_part = 0;
    int32_t frac_part = 0;
    int32_t frac_scale = 1;
    unsigned int_digits = 0u;

    if (i < n && (s[i] == '+' || s[i] == '-')) {
        negative = s[i] == '-';
        i++;
    }
    while (i < n && is_digit(s[i])) {
        if (++int_digits > 3u) {
            return false;
        }
        int_part = int_part * 10 + (int32_t)(s[i] - '0');
        i++;
    }
    if (int_digits == 0u) {
        return false;
    }
    if (i < n && s[i] == '.') {
        unsigned frac_digits = 0u;
        i++;
        while (i < n && is_digit(s[i])) {
            if (++frac_digits > 2u) {
                return false;
            }
            frac_part = frac_part * 10 + (int32_t)(s[i] - '0');
            frac_scale *= 10;
            i++;
        }
        if (frac_digits == 0u) {
            return false;
        }
    }
    if (i != n) {
        return false;
    }
    const int32_t hundredths = int_part * 100 + frac_part * (100 / frac_scale);
    *value = (float)(negative ? -hundredths : hundredths) / 100.0f;
    return true;
}

tcu_parse_status_t tcu_parse_command(const char *line, size_t len, tcu_command_t *cmd)
{
    size_t start = 0u;
    size_t end = len;
    cmd->type = TCU_CMD_NONE;
    cmd->value = 0.0f;

    while (start < end && line[start] == ' ') {
        start++;
    }
    while (end > start && line[end - 1u] == ' ') {
        end--;
    }
    if (start == end) {
        return TCU_PARSE_EMPTY;
    }
    size_t word_end = start;
    while (word_end < end && line[word_end] != ' ') {
        word_end++;
    }
    const char *word = &line[start];
    const size_t word_len = word_end - start;
    size_t arg = word_end;
    while (arg < end && line[arg] == ' ') {
        arg++;
    }
    const bool has_arg = arg < end;

    static const struct {
        const char *keyword;
        tcu_cmd_type_t type;
    } simple[] = {
        {"START", TCU_CMD_START}, {"STOP", TCU_CMD_STOP}, {"RESET", TCU_CMD_RESET}, {"STATUS", TCU_CMD_STATUS}};
    for (size_t k = 0u; k < sizeof simple / sizeof simple[0]; k++) {
        if (word_equals(word, word_len, simple[k].keyword)) {
            if (has_arg) {
                return TCU_PARSE_SYNTAX;
            }
            cmd->type = simple[k].type;
            return TCU_PARSE_OK;
        }
    }
    if (word_equals(word, word_len, "SP")) {
        float value = 0.0f;
        if (!has_arg || !parse_decimal(&line[arg], end - arg, &value)) {
            return TCU_PARSE_SYNTAX;
        }
        cmd->type = TCU_CMD_SETPOINT;
        cmd->value = value;
        return TCU_PARSE_OK;
    }
    return TCU_PARSE_UNKNOWN;
}

const char *tcu_command_name(tcu_cmd_type_t type)
{
    switch (type) {
    case TCU_CMD_START:
        return "START";
    case TCU_CMD_STOP:
        return "STOP";
    case TCU_CMD_RESET:
        return "RESET";
    case TCU_CMD_SETPOINT:
        return "SP";
    case TCU_CMD_STATUS:
        return "STATUS";
    case TCU_CMD_NONE:
    default:
        return "NONE";
    }
}

const char *tcu_cmd_result_name(tcu_cmd_result_t result)
{
    switch (result) {
    case TCU_CMD_RESULT_OK:
        return "OK";
    case TCU_CMD_RESULT_REJ_STATE:
        return "REJ_STATE";
    case TCU_CMD_RESULT_REJ_RANGE:
        return "REJ_RANGE";
    case TCU_CMD_RESULT_REJ_ACTIVE:
        return "REJ_ACTIVE";
    case TCU_CMD_RESULT_NONE:
    default:
        return "NONE";
    }
}

/* ---- transmit side ----------------------------------------------------------------------------- */
uint8_t tcu_checksum(const char *payload, size_t len)
{
    uint8_t x = 0u;
    for (size_t i = 0u; i < len; i++) {
        x ^= (uint8_t)payload[i];
    }
    return x;
}

static const char HEX[] = "0123456789ABCDEF";

size_t tcu_frame(char *buf, size_t cap, const char *payload, size_t len)
{
    const size_t total = len + 6u; /* '$' payload '*' X X '\r' '\n' */
    if (cap < total + 1u) {
        return 0u;
    }
    const uint8_t cs = tcu_checksum(payload, len);
    buf[0] = '$';
    for (size_t i = 0u; i < len; i++) {
        buf[1u + i] = payload[i];
    }
    buf[len + 1u] = '*';
    buf[len + 2u] = HEX[cs >> 4];
    buf[len + 3u] = HEX[cs & 0x0Fu];
    buf[len + 4u] = '\r';
    buf[len + 5u] = '\n';
    buf[total] = '\0';
    return total;
}

size_t tcu_format_u32(char *buf, size_t cap, uint32_t value)
{
    char tmp[10];
    size_t n = 0u;
    do {
        tmp[n++] = (char)('0' + (value % 10u));
        value /= 10u;
    } while (value != 0u);
    if (cap < n + 1u) {
        return 0u;
    }
    for (size_t i = 0u; i < n; i++) {
        buf[i] = tmp[n - 1u - i];
    }
    buf[n] = '\0';
    return n;
}

size_t tcu_format_fixed(char *buf, size_t cap, float value, unsigned decimals)
{
    static const float scales[] = {1.0f, 10.0f, 100.0f, 1000.0f};
    static const uint32_t iscales[] = {1u, 10u, 100u, 1000u};
    if (decimals > 3u) {
        return 0u;
    }
    if (!isfinite(value)) {
        if (cap < 4u) {
            return 0u;
        }
        buf[0] = 'N';
        buf[1] = 'a';
        buf[2] = 'N';
        buf[3] = '\0';
        return 3u;
    }
    const float limit = 999999999.0f; /* keeps the scaled value inside int32 */
    const float scaled = tcu_clampf(value * scales[decimals], -limit, limit);
    const bool negative = scaled < 0.0f;
    const uint32_t mag = (uint32_t)((negative ? -scaled : scaled) + 0.5f); /* half away from zero */
    char digits[12];
    size_t n = tcu_format_u32(digits, sizeof digits, mag / iscales[decimals]);
    size_t pos = 0u;
    const size_t need = (negative && mag != 0u ? 1u : 0u) + n + (decimals ? 1u + decimals : 0u) + 1u;
    if (cap < need) {
        return 0u;
    }
    if (negative && mag != 0u) {
        buf[pos++] = '-';
    }
    for (size_t i = 0u; i < n; i++) {
        buf[pos++] = digits[i];
    }
    if (decimals != 0u) {
        uint32_t frac = mag % iscales[decimals];
        buf[pos++] = '.';
        for (unsigned d = decimals; d > 0u; d--) {
            buf[pos + d - 1u] = (char)('0' + (frac % 10u));
            frac /= 10u;
        }
        pos += decimals;
    }
    buf[pos] = '\0';
    return pos;
}

/* Small append helper over a bounded buffer: sets *ok = false once anything did not fit. */
typedef struct {
    char *buf;
    size_t cap;
    size_t len;
    bool ok;
} sink_t;

static void put_str(sink_t *s, const char *str)
{
    for (; s->ok && *str != '\0'; str++) {
        if (s->len + 1u >= s->cap) {
            s->ok = false;
            return;
        }
        s->buf[s->len++] = *str;
    }
    if (s->ok) {
        s->buf[s->len] = '\0';
    }
}

static void put_fixed(sink_t *s, float v, unsigned decimals)
{
    char tmp[16];
    if (tcu_format_fixed(tmp, sizeof tmp, v, decimals) == 0u) {
        s->ok = false;
        return;
    }
    put_str(s, tmp);
}

static void put_u32(sink_t *s, uint32_t v)
{
    char tmp[12];
    (void)tcu_format_u32(tmp, sizeof tmp, v);
    put_str(s, tmp);
}

static void put_hex8(sink_t *s, uint32_t v)
{
    const char tmp[3] = {HEX[(v >> 4) & 0x0Fu], HEX[v & 0x0Fu], '\0'};
    put_str(s, tmp);
}

static size_t finish(char *buf, size_t cap, const sink_t *s)
{
    return s->ok ? tcu_frame(buf, cap, s->buf, s->len) : 0u;
}

size_t tcu_format_telemetry(char *buf, size_t cap, uint32_t t_ms, const tcu_outputs_t *out)
{
    char payload[TCU_FRAME_MAX];
    sink_t s = {payload, sizeof payload, 0u, true};
    put_str(&s, "TCU,");
    put_u32(&s, t_ms);
    put_str(&s, ",");
    put_str(&s, tcu_state_name(out->state));
    put_str(&s, ",");
    put_fixed(&s, out->temp_raw_c, 2u);
    put_str(&s, ",");
    put_fixed(&s, out->temp_filt_c, 2u);
    put_str(&s, ",");
    put_fixed(&s, out->setpoint_c, 2u);
    put_str(&s, ",");
    put_fixed(&s, out->duty * 100.0f, 1u);
    put_str(&s, ",");
    put_hex8(&s, out->faults_latched);
    put_str(&s, ",");
    put_hex8(&s, out->faults_active);
    return finish(buf, cap, &s);
}

size_t tcu_format_event(char *buf, size_t cap, uint32_t t_ms, const char *kind, const char *arg1, const char *arg2)
{
    char payload[TCU_FRAME_MAX];
    sink_t s = {payload, sizeof payload, 0u, true};
    put_str(&s, "EVT,");
    put_u32(&s, t_ms);
    put_str(&s, ",");
    put_str(&s, kind);
    put_str(&s, ",");
    put_str(&s, arg1);
    if (arg2 != NULL) {
        put_str(&s, ",");
        put_str(&s, arg2);
    }
    return finish(buf, cap, &s);
}
