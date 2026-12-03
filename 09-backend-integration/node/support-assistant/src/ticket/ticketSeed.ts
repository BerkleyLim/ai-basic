import { log } from '../log';
import type { TicketRepository } from './ticketRepository';

/** 연습용 샘플 문의 (= TicketDataInitializer). 테이블이 비어 있을 때만 넣는다. */
export async function seedTickets(repository: TicketRepository): Promise<void> {
  if ((await repository.count()) > 0) return;
  await repository.insert({
    customerName: '김민수',
    title: '환불 문의',
    content: '주문한 지 10일 됐는데 아직 상품을 못 받았어요. 환불 가능한가요?',
  });
  await repository.insert({
    customerName: '이지은',
    title: '로그인 오류',
    content: '비밀번호를 변경한 뒤로 로그인이 안 됩니다. 계속 비밀번호가 틀렸다고 나와요.',
  });
  await repository.insert({
    customerName: '박준호',
    title: '단체 주문',
    content: '다음 달에 회사 행사용으로 50개 정도 주문하려고 하는데 할인이 되나요?',
  });
  log.info('샘플 문의 3건 등록');
}
