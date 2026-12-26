import { useState, useEffect } from 'react';
import { api } from '../api';
import './ReferralsPage.css';

// 1 credit = 1 cent, so reward amounts in cents display 1:1 as credits.
function formatCents(cents) {
  return `${Number(cents || 0).toLocaleString('en-US')} credits`;
}

/* ─── Inline icons ─────────────────────────────────────────────────────────── */
function IconWhatsApp() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M17.47 14.38c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.65.07-.3-.15-1.26-.46-2.4-1.48-.89-.79-1.49-1.77-1.66-2.07-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.07-.15-.67-1.62-.92-2.22-.24-.58-.49-.5-.67-.51l-.57-.01c-.2 0-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48 0 1.46 1.06 2.87 1.21 3.07.15.2 2.09 3.2 5.07 4.49.71.31 1.26.49 1.69.62.71.23 1.36.2 1.87.12.57-.09 1.76-.72 2.01-1.41.25-.7.25-1.29.17-1.41-.07-.13-.27-.2-.57-.35zM12.04 21.5h-.01a9.4 9.4 0 0 1-4.79-1.31l-.34-.2-3.56.93.95-3.47-.22-.36a9.38 9.38 0 0 1-1.44-5A9.43 9.43 0 0 1 18.7 5.85a9.36 9.36 0 0 1 2.76 6.66c0 5.2-4.23 9.43-9.42 9.43zM20.52 3.49A11.78 11.78 0 0 0 12.04.01C5.5.01.18 5.33.18 11.87c0 2.09.55 4.13 1.59 5.93L.08 24l6.34-1.66a11.82 11.82 0 0 0 5.62 1.43h.01c6.54 0 11.86-5.32 11.86-11.86 0-3.17-1.23-6.15-3.39-8.42z" />
    </svg>
  );
}

function IconTelegram() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M21.94 4.16 18.6 20.07c-.25 1.1-.91 1.38-1.84.86l-5.08-3.74-2.45 2.36c-.27.27-.5.5-1.03.5l.37-5.18 9.43-8.52c.41-.36-.09-.56-.63-.2L6.71 13.5l-5.02-1.57c-1.09-.34-1.12-1.09.23-1.62L20.5 2.78c.91-.34 1.7.21 1.44 1.38z" />
    </svg>
  );
}

function IconEmail() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="M3 7l9 6 9-6" />
    </svg>
  );
}

function IconSms() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
    </svg>
  );
}

function IconShare() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="18" cy="5" r="3" />
      <circle cx="6" cy="12" r="3" />
      <circle cx="18" cy="19" r="3" />
      <line x1="8.59" y1="13.51" x2="15.42" y2="17.49" />
      <line x1="15.41" y1="6.51" x2="8.59" y2="10.49" />
    </svg>
  );
}

function IconCopy() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
    </svg>
  );
}

function IconX() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24h-6.65l-5.21-6.817-5.96 6.817H1.69l7.73-8.835L1.254 2.25H8.08l4.71 6.231 5.454-6.231zm-1.161 17.52h1.833L7.084 4.126H5.117l11.966 15.644z" />
    </svg>
  );
}

function IconInstagram() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="2" y="2" width="20" height="20" rx="5" ry="5" />
      <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z" />
      <line x1="17.5" y1="6.5" x2="17.51" y2="6.5" />
    </svg>
  );
}

function IconLinkedIn() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.34V9h3.42v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.45v6.29zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.22.79 24 1.77 24h20.45c.98 0 1.78-.78 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z" />
    </svg>
  );
}

const hasNativeShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function';

export default function ReferralsPage() {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [linkCopied, setLinkCopied] = useState(false);
  const [msgCopied, setMsgCopied] = useState(false);
  const [msgIndex, setMsgIndex] = useState(0);

  useEffect(() => {
    api.getReferralStatus()
      .then(setStatus)
      .catch((e) => setError(e.message || 'Could not load your referral details.'))
      .finally(() => setLoading(false));
  }, []);

  const copyToClipboard = async (text, setFlag, action) => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setFlag(true);
      setTimeout(() => setFlag(false), 1800);
      api.trackReferralClick(action).catch(() => {});
    } catch { /* clipboard blocked — user can select manually */ }
  };

  const shareMessage = status?.share_messages?.[msgIndex] || status?.link || '';
  const shareLink = status?.link || '';
  // Telegram and LinkedIn render a preview card for the URL; pass the message
  // text without the link so the URL isn't duplicated in the body.
  const messageWithoutLink = shareLink ? shareMessage.replace(shareLink, '').trim() : shareMessage;

  const copyLink = () => copyToClipboard(shareLink, setLinkCopied, 'copy_link');
  const copyMessage = () => copyToClipboard(shareMessage, setMsgCopied, 'copy_message');

  const openExternal = (action, url) => {
    api.trackReferralClick(action).catch(() => {});
    window.open(url, '_blank', 'noopener');
  };

  const onWhatsApp = () =>
    openExternal('whatsapp', `https://wa.me/?text=${encodeURIComponent(shareMessage)}`);

  const onTelegram = () =>
    openExternal(
      'telegram',
      `https://t.me/share/url?url=${encodeURIComponent(shareLink)}&text=${encodeURIComponent(messageWithoutLink)}`
    );

  const onEmail = () => {
    api.trackReferralClick('email').catch(() => {});
    window.location.href = `mailto:?subject=${encodeURIComponent('Try LLM Fusion')}&body=${encodeURIComponent(shareMessage)}`;
  };

  const onSms = () => {
    api.trackReferralClick('sms').catch(() => {});
    window.location.href = `sms:?&body=${encodeURIComponent(shareMessage)}`;
  };

  const onNativeShare = async () => {
    api.trackReferralClick('native_share').catch(() => {});
    try {
      await navigator.share({ title: 'LLM Fusion', text: messageWithoutLink, url: shareLink });
    } catch { /* user cancelled */ }
  };

  const onShareX = () =>
    openExternal('share_x', `https://twitter.com/intent/tweet?text=${encodeURIComponent(shareMessage)}`);

  const onShareLinkedin = () =>
    openExternal(
      'share_linkedin',
      `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(shareLink)}`
    );

  const onFollowInstagram = () =>
    openExternal('follow_instagram', `https://instagram.com/${status?.instagram_handle}`);

  if (loading) return <div className="ref-loading">Loading…</div>;
  if (error) return <div className="ref-page"><div className="ref-error">{error}</div></div>;

  const earned = status.rewards_earned_cents || 0;
  const cap = status.cap_cents || 0;
  const progressPct = cap ? Math.min(100, (earned / cap) * 100) : 0;

  return (
    <div className="ref-page">
      <div className="ref-hero">
        <div className="ref-hero-badge">Free {formatCents(status.reward_per_referral_cents)}</div>
        <h2>Invite friends, earn credits</h2>
        <p className="ref-hero-sub">
          Get <strong>{formatCents(status.reward_per_referral_cents)}</strong> when your first friend signs up,
          then another <strong>{formatCents(status.reward_per_referral_cents)}</strong> for every 3 signups after
          that — up to <strong>{formatCents(status.cap_cents)}</strong> in total.
        </p>
      </div>

      {/* Progress cards */}
      <div className="ref-cards">
        <div className="ref-card">
          <div className="ref-card-label">Friends joined</div>
          <div className="ref-card-value">{status.referred_count}</div>
        </div>
        <div className="ref-card">
          <div className="ref-card-label">Credit earned</div>
          <div className="ref-card-value">{formatCents(earned)}</div>
          <div className="ref-card-sub">of {formatCents(cap)} max</div>
        </div>
        <div className="ref-card">
          <div className="ref-card-label">{status.cap_reached ? 'Status' : 'Next reward'}</div>
          {status.cap_reached ? (
            <div className="ref-card-value ref-card-done">Maxed out 🎉</div>
          ) : (
            <div className="ref-card-value">
              {status.next_milestone_in}
              <span className="ref-card-value-unit"> more {status.next_milestone_in === 1 ? 'signup' : 'signups'}</span>
            </div>
          )}
        </div>
      </div>

      <div className="ref-progress-track">
        <div className="ref-progress-fill" style={{ width: `${progressPct}%` }} />
      </div>

      {/* Referral link */}
      <h3>Your referral link</h3>
      <div className="ref-link-row">
        <input data-testid="referrals-link-input" className="ref-link-input" value={status.link} readOnly onFocus={(e) => e.target.select()} />
        <button data-testid="referrals-copy-link" className="ref-copy-btn" onClick={copyLink}>{linkCopied ? 'Copied ✓' : 'Copy'}</button>
      </div>

      {/* Share */}
      <h3>Share it</h3>
      {status.share_messages?.length > 1 && (
        <div className="ref-msg-picker">
          {status.share_messages.map((_, i) => (
            <button
              key={i}
              data-testid="referrals-message-chip"
              className={`ref-msg-chip ${i === msgIndex ? 'active' : ''}`}
              onClick={() => setMsgIndex(i)}
            >
              Message {i + 1}
            </button>
          ))}
        </div>
      )}
      <div className="ref-share-preview">
        <div className="ref-share-preview-text">{shareMessage}</div>
        <button data-testid="referrals-copy-message" className="ref-share-preview-copy" onClick={copyMessage} title="Copy message">
          <IconCopy /> {msgCopied ? 'Copied ✓' : 'Copy'}
        </button>
      </div>

      <div className="ref-group-label">Share to a contact or post it</div>
      <div className="ref-share-actions">
        <button data-testid="referrals-share-whatsapp" className="ref-share-btn ref-whatsapp" onClick={onWhatsApp}>
          <IconWhatsApp /> Share on WhatsApp
        </button>
        <button data-testid="referrals-share-telegram" className="ref-share-btn ref-telegram" onClick={onTelegram}>
          <IconTelegram /> Share on Telegram
        </button>
        <button data-testid="referrals-share-email" className="ref-share-btn ref-email" onClick={onEmail}>
          <IconEmail /> Share via Email
        </button>
        <button data-testid="referrals-share-sms" className="ref-share-btn ref-sms" onClick={onSms}>
          <IconSms /> Share via SMS
        </button>
        {hasNativeShare && (
          <button data-testid="referrals-share-native" className="ref-share-btn ref-native-share" onClick={onNativeShare}>
            <IconShare /> More…
          </button>
        )}
        <button data-testid="referrals-share-x" className="ref-share-btn ref-x" onClick={onShareX}>
          <IconX /> Share on X
        </button>
        <button data-testid="referrals-share-linkedin" className="ref-share-btn ref-linkedin" onClick={onShareLinkedin}>
          <IconLinkedIn /> Share on LinkedIn
        </button>
      </div>

      <div className="ref-group-label ref-group-label--muted">Follow us</div>
      <div className="ref-share-actions">
        <button data-testid="referrals-follow-instagram" className="ref-share-btn ref-ig" onClick={onFollowInstagram}>
          <IconInstagram /> Follow on Instagram
        </button>
      </div>

      <p className="ref-fineprint">
        Credit is awarded only for verified signups through your link. Self-referrals don't count.
        Following us on social helps us grow, but rewards are tied to signups.
      </p>
    </div>
  );
}
