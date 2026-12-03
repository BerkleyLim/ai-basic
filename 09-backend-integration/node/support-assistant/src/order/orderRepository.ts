import type pg from 'pg';
import type { Order } from './order';

/** 주문 저장소 (= CustomerOrderRepository). 조회 전용 + 샘플 넣기용 insert 만. */
const COLUMNS = `id AS "orderId", customer_name AS "customerName", item, quantity, status,
  ordered_at AS "orderedAt", delivered_at AS "deliveredAt", carrier_note AS "carrierNote"`;

/** 테이블이 없으면 만든다. id 는 기존 시스템의 주문번호를 그대로 쓰므로 IDENTITY 가 아니다 */
export async function initOrderSchema(pool: pg.Pool): Promise<void> {
  await pool.query('CREATE SCHEMA IF NOT EXISTS support_node');
  await pool.query(`
    CREATE TABLE IF NOT EXISTS support_node.customer_order (
      id            BIGINT       PRIMARY KEY,
      customer_name VARCHAR(255) NOT NULL,
      item          VARCHAR(255) NOT NULL,
      quantity      INT          NOT NULL,
      status        VARCHAR(20)  NOT NULL,
      ordered_at    DATE         NOT NULL,
      delivered_at  DATE,
      carrier_note  VARCHAR(255)
    )`);
}

export class OrderRepository {
  constructor(private readonly pool: pg.Pool) {}

  /** = findByCustomerNameOrderByOrderedAtDesc */
  async findByCustomer(customerName: string): Promise<Order[]> {
    const { rows } = await this.pool.query<Order>(
      `SELECT ${COLUMNS} FROM support_node.customer_order WHERE customer_name = $1 ORDER BY ordered_at DESC`,
      [customerName],
    );
    return rows;
  }

  async findById(orderId: number): Promise<Order | null> {
    const { rows } = await this.pool.query<Order>(`SELECT ${COLUMNS} FROM support_node.customer_order WHERE id = $1`, [orderId]);
    return rows[0] ?? null;
  }

  async count(): Promise<number> {
    const { rows } = await this.pool.query<{ n: number }>('SELECT count(*)::int AS n FROM support_node.customer_order');
    return rows[0]?.n ?? 0;
  }

  async insert(o: Order): Promise<void> {
    await this.pool.query(
      `INSERT INTO support_node.customer_order (id, customer_name, item, quantity, status, ordered_at, delivered_at, carrier_note)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8)`,
      [o.orderId, o.customerName, o.item, o.quantity, o.status, o.orderedAt, o.deliveredAt, o.carrierNote],
    );
  }
}
