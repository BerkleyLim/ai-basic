import { log } from '../log';
import type { OrderRepository } from './orderRepository';

/** 연습용 샘플 주문 (= OrderDataInitializer, 02 MCP 서버의 support_data.py 와 같은 데이터). 테이블이 비어 있을 때만. */
export async function seedOrders(repository: OrderRepository): Promise<void> {
  if ((await repository.count()) > 0) return;
  await repository.insert({
    orderId: 1001, customerName: '김민수', item: '무선 이어폰', quantity: 1, status: 'DELAYED',
    orderedAt: '2026-11-21', deliveredAt: null, carrierNote: '물류센터 출고 지연',
  });
  await repository.insert({
    orderId: 1002, customerName: '김민수', item: '충전 케이블', quantity: 2, status: 'DELIVERED',
    orderedAt: '2026-10-02', deliveredAt: '2026-10-04', carrierNote: null,
  });
  await repository.insert({
    orderId: 1003, customerName: '이지은', item: '노트북 파우치', quantity: 1, status: 'SHIPPING',
    orderedAt: '2026-11-29', deliveredAt: null, carrierNote: null,
  });
  log.info('샘플 주문 3건 등록');
}
