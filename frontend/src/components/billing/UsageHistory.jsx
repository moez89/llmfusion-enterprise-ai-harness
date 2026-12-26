import { creditAmount } from '../../lib/credits';
import './UsageHistory.css';

function formatSignedCredits(cents) {
  const sign = cents < 0 ? '−' : '+';
  return `${sign}${creditAmount(Math.abs(cents))} credits`;
}

function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

export default function UsageHistory({ usage }) {
  const { queries = [], transactions = [] } = usage;

  return (
    <div className="usage-history">
      <h3>Recent Activity</h3>

      <div className="usage-columns">
        <div className="usage-col">
          <h4>Queries</h4>
          {queries.length === 0 ? (
            <p className="usage-empty">No queries yet</p>
          ) : (
            <table className="usage-table">
              <tbody>
                {queries.map(q => (
                  <tr key={q.id}>
                    <td>{q.models_count} models</td>
                    <td className="usage-source">{q.source}</td>
                    <td className="usage-cost">{creditAmount(q.cost_cents)} credits</td>
                    <td className="usage-date">{formatDate(q.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="usage-col">
          <h4>Transactions</h4>
          {transactions.length === 0 ? (
            <p className="usage-empty">No transactions yet</p>
          ) : (
            <table className="usage-table">
              <tbody>
                {transactions.map(t => (
                  <tr key={t.id}>
                    <td>{t.description}</td>
                    <td className={`usage-amount ${t.amount_cents < 0 ? 'debit' : 'credit'}`}>
                      {formatSignedCredits(t.amount_cents)}
                    </td>
                    <td className="usage-date">{formatDate(t.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
