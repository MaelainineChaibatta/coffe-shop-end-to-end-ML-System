import { ArrowUpRight, ReceiptText } from "lucide-react";
import type { Transaction } from "../types";

const money = (value: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
  }).format(value);

export function TransactionsTable({ transactions }: { transactions: Transaction[] }) {
  return (
    <article className="panel transactions-panel" id="transactions">
      <div className="panel-header compact">
        <div>
          <span className="eyebrow">LIVE FEED</span>
          <h2>Recent transactions</h2>
        </div>
        <span className="table-count">{transactions.length} latest</span>
      </div>

      {transactions.length ? (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Order</th>
                <th>Coffee</th>
                <th>Qty</th>
                <th>Revenue</th>
                <th>Profit</th>
              </tr>
            </thead>
            <tbody>
              {transactions.slice(0, 10).map((transaction) => (
                <tr key={transaction.transaction_id}>
                  <td>{String(transaction.hour).padStart(2, "0")}:{String(transaction.minute).padStart(2, "0")}</td>
                  <td><span className="order-id">{transaction.transaction_id.slice(-8)}</span></td>
                  <td>
                    <div className="coffee-cell">
                      <span className="coffee-dot" />
                      {transaction.coffee_type}
                    </div>
                  </td>
                  <td>{transaction.quantity}</td>
                  <td>{money(transaction.order_revenue)}</td>
                  <td className="profit-cell">
                    {money(transaction.profit)} <ArrowUpRight size={13} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="empty-table">
          <div><ReceiptText size={24} /></div>
          <strong>The counter is quiet</strong>
          <span>Start the stream and new orders will appear here automatically.</span>
        </div>
      )}
    </article>
  );
}

