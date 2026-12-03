package practice.step03;

import org.junit.jupiter.api.Test;
import practice.step03.ClassificationParser.Category;
import practice.step03.ClassificationParser.InvalidResultException;
import practice.step03.ClassificationParser.Urgency;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** Step03 실습 채점 — 전부 초록이면 성공. 테스트는 고치지 말 것. */
class ClassificationParserTest {

    private final ClassificationParser parser = new ClassificationParser();

    @Test
    void 정상_JSON() {
        var r = parser.parse("{\"category\":\"REFUND\",\"urgency\":\"HIGH\",\"reason\":\" 10일째 미수령 \"}");
        assertThat(r.category()).isEqualTo(Category.REFUND);
        assertThat(r.urgency()).isEqualTo(Urgency.HIGH);
        assertThat(r.reason()).isEqualTo("10일째 미수령");
    }

    @Test
    void 코드블록으로_감싼_JSON_과_소문자() {
        var r = parser.parse("```json\n{\"category\":\"account\",\"urgency\":\"low\",\"reason\":\"로그인 불가\"}\n```");
        assertThat(r.category()).isEqualTo(Category.ACCOUNT);
        assertThat(r.urgency()).isEqualTo(Urgency.LOW);
    }

    @Test
    void 한국어_값() {
        assertThat(parser.parse("{\"category\":\"배송 문의\",\"urgency\":\"긴급\",\"reason\":\"r\"}").category()).isEqualTo(Category.DELIVERY);
        assertThat(parser.parse("{\"category\":\"로그인\",\"urgency\":\"높음\",\"reason\":\"r\"}").urgency()).isEqualTo(Urgency.HIGH);
    }

    @Test
    void 모르는_값은_OTHER_와_NORMAL() {
        var r = parser.parse("{\"category\":\"칭찬\",\"urgency\":\"???\",\"reason\":\"r\"}");
        assertThat(r.category()).isEqualTo(Category.OTHER);
        assertThat(r.urgency()).isEqualTo(Urgency.NORMAL);
        assertThat(parser.parse("{\"reason\":\"필드가 빠짐\"}").category()).isEqualTo(Category.OTHER);
    }

    @Test
    void 쓸_수_없는_결과는_예외() {
        assertThatThrownBy(() -> parser.parse("분류: 환불")).isInstanceOf(InvalidResultException.class);
        assertThatThrownBy(() -> parser.parse("{\"category\":\"REFUND\",\"urgency\":\"HIGH\"}")).isInstanceOf(InvalidResultException.class);
        assertThatThrownBy(() -> parser.parse("{\"category\":\"REFUND\",\"reason\":\"   \"}")).isInstanceOf(InvalidResultException.class);
        assertThatThrownBy(() -> parser.parse(null)).isInstanceOf(InvalidResultException.class);
    }
}
