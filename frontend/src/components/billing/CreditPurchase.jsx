import { useState } from 'react';
import { api } from '../../api';
import './CreditPurchase.css';

const DEFAULT_MIN_CENTS = 500;

export default function CreditPurchase({ packs, minTopupCents = DEFAULT_MIN_CENTS }) {
  const [busy, setBusy] = useState(false);
  const [customAmount, setCustomAmount] = useState('');
  const [error, setError] = useState('');

  const minDollars = Math.ceil(minTopupCents / 100);

  const handleBuy = async (amountCents) => {
    setBusy(true);
    setError('');
    try {
      const { url } = await api.checkoutCredits({ amount_cents: amountCents });
      window.location.href = url;
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  };

  const handleCustomBuy = () => {
    const dollars = parseFloat(customAmount);
    if (!Number.isFinite(dollars)) {
      setError('Enter a dollar amount.');
      return;
    }
    const cents = Math.round(dollars * 100);
    if (cents < minTopupCents) {
      setError(`Minimum top-up is $${minDollars}.`);
      return;
    }
    handleBuy(cents);
  };

  return (
    <div className="credit-purchase">
      <h3>Top up credits</h3>
      <p className="credit-purchase-sub">
        $1 = 100 credits. Credits never expire. Minimum top-up is <strong>${minDollars}</strong>.
      </p>

      <div className="packs-grid">
        {packs.map(pack => (
          <button
            key={pack.id}
            data-testid="credit-purchase-pack"
            className="pack-card"
            disabled={busy}
            onClick={() => handleBuy(pack.amount_cents)}
          >
            <span className="pack-amount">{pack.label}</span>
            <span className="pack-action">{busy ? 'Redirecting…' : 'Buy'}</span>
          </button>
        ))}
      </div>

      <div className="custom-amount">
        <label htmlFor="custom-topup">Custom amount</label>
        <div className="custom-amount-row">
          <span className="dollar-sign">$</span>
          <input
            data-testid="credit-purchase-custom-input"
            id="custom-topup"
            type="number"
            min={minDollars}
            step="1"
            placeholder={`${minDollars} or more`}
            value={customAmount}
            onChange={(e) => { setCustomAmount(e.target.value); setError(''); }}
            disabled={busy}
          />
          <button
            data-testid="credit-purchase-custom-buy"
            className="custom-amount-btn"
            disabled={busy || !customAmount}
            onClick={handleCustomBuy}
          >
            {busy ? 'Redirecting…' : 'Buy'}
          </button>
        </div>
        {error && <div className="custom-amount-error">{error}</div>}
      </div>
    </div>
  );
}
