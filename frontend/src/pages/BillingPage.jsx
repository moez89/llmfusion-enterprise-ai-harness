import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../api';
import CreditPurchase from '../components/billing/CreditPurchase';
import UsageHistory from '../components/billing/UsageHistory';
import { creditAmount } from '../lib/credits';
import './BillingPage.css';

const BILLING_FAQ = [
  {
    q: 'What is a credit?',
    a: 'One credit equals one cent ($0.01) of usage at our pay-as-you-go rate — $1 buys 100 credits. Each council query deducts credits based on the models your council actually used.',
  },
  {
    q: 'Do credits expire?',
    a: 'Never. Credits stay in your account indefinitely — there is no monthly reset and nothing to lose if you take a break.',
  },
  {
    q: 'What happens when I run out?',
    a: 'Just top up. The minimum top-up is $5 (500 credits), and you can buy more any time — credits are added on top of whatever you have left.',
  },
  {
    q: 'Are credits refundable?',
    a: 'No. Credits are non-refundable and have no cash value, because we incur model-provider costs the moment your council runs. See the Terms of Service for details.',
  },
];

export default function BillingPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [subscription, setSubscription] = useState(null);
  const [credits, setCredits] = useState(null);
  const [packs, setPacks] = useState([]);
  const [minTopupCents, setMinTopupCents] = useState(500);
  const [usage, setUsage] = useState(null);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState('');

  useEffect(() => {
    if (searchParams.get('success')) {
      setBanner('✓ Payment successful! Your account has been updated.');
      searchParams.delete('success');
      setSearchParams(searchParams, { replace: true });
    } else if (searchParams.get('canceled')) {
      setBanner('Checkout canceled.');
      searchParams.delete('canceled');
      setSearchParams(searchParams, { replace: true });
    }
  }, []);

  const load = async () => {
    try {
      const [sub, cred, pk, us] = await Promise.all([
        api.getSubscription(), api.getCredits(),
        api.getCreditPacks(), api.getUsage(),
      ]);
      setSubscription(sub);
      setCredits(cred);
      setPacks(pk.packs || []);
      if (typeof pk.min_topup_cents === 'number') setMinTopupCents(pk.min_topup_cents);
      setUsage(us);
    } catch (e) {
      setBanner(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleManageBilling = async () => {
    try {
      const { url } = await api.billingPortal();
      window.location.href = url;
    } catch (e) {
      alert(e.message);
    }
  };

  if (loading) return <div className="billing-loading">Loading…</div>;

  return (
    <div className="billing-page">
      <h2>Billing &amp; Usage</h2>

      {banner && <div className="billing-banner">{banner}</div>}

      {/* Current status cards */}
      <div className="billing-cards">
        <div className="billing-card">
          <div className="card-label">Credit Balance</div>
          <div className="card-value">{creditAmount(credits?.balance_cents || 0)} <span className="card-unit">credits</span></div>
          <div className="card-sub">Credits never expire</div>
        </div>

        <div className="billing-card">
          <div className="card-label">Billing</div>
          <div className="card-value">Pay as you go</div>
          <div className="card-sub">Prepaid credits — top up any time, $5 minimum</div>
        </div>
      </div>

      {subscription?.has_stripe_customer && (
        <button data-testid="billing-manage-billing" className="manage-billing-btn" onClick={handleManageBilling}>
          Manage billing &amp; payment methods →
        </button>
      )}

      <CreditPurchase packs={packs} minTopupCents={minTopupCents} />

      {usage && <UsageHistory usage={usage} />}

      <div className="billing-faq">
        <h3>Credits FAQ</h3>
        {BILLING_FAQ.map(({ q, a }) => (
          <details key={q} className="billing-faq-item">
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
        <p className="billing-faq-more">
          More questions? See the full <a href="/faq">FAQ</a>.
        </p>
      </div>
    </div>
  );
}
