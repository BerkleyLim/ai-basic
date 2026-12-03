package com.example.assistant.assistant.classify;

import com.example.assistant.common.AiResponseException;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** step03: LLM 분류 JSON 검증. LLM 없이 실제로 나올 법한 출력으로 테스트한다. */
class ClassificationParserTest {

    private final ClassificationParser parser = new ClassificationParser(JsonMapper.builder().build());

    @Test
    void 정상_JSON() {
        var r = parser.parse("{\"category\":\"REFUND\",\"urgency\":\"HIGH\",\"reason\":\"10일째 미수령, 환불 요청\"}");
        assertThat(r.category()).isEqualTo(TicketCategory.REFUND);
        assertThat(r.urgency()).isEqualTo(Urgency.HIGH);
        assertThat(r.reason()).isEqualTo("10일째 미수령, 환불 요청");
    }

    @Test
    void 코드블록으로_감싼_JSON() {
        var r = parser.parse("```json\n{\"category\":\"account\",\"urgency\":\"normal\",\"reason\":\"로그인 불가\"}\n```");
        assertThat(r.category()).isEqualTo(TicketCategory.ACCOUNT);
        assertThat(r.urgency()).isEqualTo(Urgency.NORMAL);
    }

    @Test
    void 한국어_값과_모르는_값() {
        assertThat(parser.parse("{\"category\":\"배송 문의\",\"urgency\":\"긴급\",\"reason\":\"r\"}").category()).isEqualTo(TicketCategory.DELIVERY);
        assertThat(parser.parse("{\"category\":\"칭찬\",\"urgency\":\"?\",\"reason\":\"r\"}").category()).isEqualTo(TicketCategory.OTHER);
        assertThat(parser.parse("{\"category\":\"칭찬\",\"urgency\":\"?\",\"reason\":\"r\"}").urgency()).isEqualTo(Urgency.NORMAL);
    }

    @Test
    void 깨진_JSON과_근거_없음은_422() {
        assertThatThrownBy(() -> parser.parse("분류: 환불")).isInstanceOf(AiResponseException.class);
        assertThatThrownBy(() -> parser.parse("{\"category\":\"REFUND\",\"urgency\":\"HIGH\"}")).isInstanceOf(AiResponseException.class);
        assertThatThrownBy(() -> parser.parse("  ")).isInstanceOf(AiResponseException.class);
    }
}
