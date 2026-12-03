import type { Order } from './order';
import type { OrderRepository } from './orderRepository';

/** 기존 주문 시스템의 조회 API 역할 (step04, = OrderService). AI 쪽은 이 서비스로 **읽기만** 한다. */
export class OrderService {
  constructor(private readonly repository: OrderRepository) {}

  findByCustomer(customerName: string): Promise<Order[]> {
    return this.repository.findByCustomer(customerName);
  }

  /** step05: 주문번호로 1건 (MCP 툴 get_order_status). 없으면 null (= Optional.empty) */
  findById(orderId: number): Promise<Order | null> {
    return this.repository.findById(orderId);
  }
}
