import { useCallback, useEffect, useState } from 'react';
import {
  approvePiPayment,
  completePiPayment,
  listPaymentHistory,
  simulateDevPayment,
} from '../../api/paymentsApi';
import { ErrorBanner } from '../../components/EmptyState';
import { ensurePiSdkInitialized, isPiBrowserRuntime, useAuth } from '../../context/AuthContext';

const PRO_PRICE_PI = 5;

export default function PiProUpgradeCard({
  organizationId,
  organizationName,
  currentPlan = 'free',
  onUpgraded,
}) {
  const { devMockEnabled, refreshSession } = useAuth();
  const [history, setHistory] = useState([]);
  const [processing, setProcessing] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');
  const [error, setError] = useState(null);

  const loadHistory = useCallback(async () => {
    try {
      const rows = await listPaymentHistory();
      setHistory(rows || []);
    } catch {
      setHistory([]);
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const hasPiPayments =
    typeof window !== 'undefined' && typeof window.Pi?.createPayment === 'function';
  const canUsePiSdk = hasPiPayments && (isPiBrowserRuntime() || import.meta.env.MODE === 'test');
  const isPro = currentPlan === 'pro';

  const handleRealPiPayment = async () => {
    setProcessing(true);
    setError(null);
    setSuccessMsg('');

    try {
      ensurePiSdkInitialized();
      await Promise.resolve(
        window.Pi.createPayment(
          {
            amount: PRO_PRICE_PI,
            memo: `PiCare Pro Workspace Upgrade (${organizationName || 'Org'})`,
            metadata: {
              payment_type: 'org_pro_upgrade',
              organization_id: organizationId,
            },
          },
          {
            onReadyForServerApproval: async (paymentId) => {
              try {
                await approvePiPayment({
                  payment_id: paymentId,
                  payment_type: 'org_pro_upgrade',
                  organization_id: organizationId,
                  amount_pi: PRO_PRICE_PI,
                  memo: `PiCare Pro Workspace Upgrade (${organizationName || 'Org'})`,
                  metadata_json: { organization_id: organizationId },
                });
              } catch (err) {
                setError(err.message || 'Server approval failed.');
                setProcessing(false);
              }
            },
            onReadyForServerCompletion: async (paymentId, txid) => {
              try {
                await completePiPayment({ payment_id: paymentId, txid });
                setSuccessMsg('Payment verified on Pi Blockchain! Organization upgraded to Pro.');
                await refreshSession({ silent: true });
                await loadHistory();
                onUpgraded?.();
              } catch (err) {
                setError(err.message || 'Payment completion failed.');
              } finally {
                setProcessing(false);
              }
            },
            onCancel: () => {
              setProcessing(false);
              setError('Pi payment was cancelled.');
            },
            onError: (err) => {
              setProcessing(false);
              setError(err?.message || 'Pi SDK payment error occurred.');
            },
          },
        ),
      );
    } catch (err) {
      setProcessing(false);
      setError(err?.message || 'Pi SDK payment initialization failed.');
    }
  };

  const handleDevSimulate = async () => {
    setProcessing(true);
    setError(null);
    setSuccessMsg('');
    try {
      await simulateDevPayment({
        payment_type: 'org_pro_upgrade',
        organization_id: organizationId,
        amount_pi: PRO_PRICE_PI,
        memo: `PiCare Pro Workspace Upgrade (${organizationName || 'Org'})`,
      });
      setSuccessMsg('Dev simulated Pi payment completed! Organization upgraded to Pro.');
      await refreshSession({ silent: true });
      await loadHistory();
      onUpgraded?.();
    } catch (err) {
      setError(err.message || 'Unable to simulate Pi payment.');
    } finally {
      setProcessing(false);
    }
  };

  return (
    <section className="ui-card p-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h2 className="text-base font-bold text-slate-900">PiCare Plan &amp; Pi Payments</h2>
            <span
              className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                isPro
                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                  : 'bg-slate-100 text-slate-700 border border-slate-200'
              }`}
            >
              {isPro ? 'PRO Active' : 'Starter Free'}
            </span>
          </div>
          <p className="text-xs text-slate-600">
            Upgrade {organizationName || 'your organization'} with Pi for unlimited applications,
            priority AI triage, and blockchain-verified receipts.
          </p>
        </div>

        <div className="text-right">
          <p className="text-xl font-extrabold text-brand-700">{PRO_PRICE_PI} π</p>
          <p className="text-[11px] text-slate-500">30 days · Pi Network</p>
        </div>
      </div>

      <ErrorBanner message={error} />
      {successMsg && (
        <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
          {successMsg}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2.5">
        {canUsePiSdk && (
          <button
            type="button"
            disabled={processing}
            onClick={handleRealPiPayment}
            className="ui-btn-primary text-xs"
          >
            {processing
              ? 'Processing Pi Payment...'
              : isPro
                ? `Extend Pro (+30 days · ${PRO_PRICE_PI} π)`
                : `Upgrade to Pro (${PRO_PRICE_PI} Pi)`}
          </button>
        )}

        {!canUsePiSdk && devMockEnabled && (
          <button
            type="button"
            disabled={processing}
            onClick={handleDevSimulate}
            className="min-h-[44px] px-4 rounded-xl bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700 disabled:opacity-50"
          >
            {processing ? 'Simulating...' : `Simulate Pro Payment (${PRO_PRICE_PI} Pi · Dev)`}
          </button>
        )}

        {!canUsePiSdk && !devMockEnabled && (
          <p className="text-xs text-slate-500">Open inside Pi Browser to complete Pi Payments.</p>
        )}
      </div>

      {history.length > 0 && (
        <div className="border-t border-slate-100 pt-3 space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Recent Pi Payment Receipts
          </p>
          <ul className="space-y-2">
            {history.slice(0, 3).map((item) => (
              <li
                key={item.id}
                className="rounded-xl bg-slate-50 border border-slate-200/80 px-3.5 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2"
              >
                <div>
                  <span className="font-semibold text-slate-800">{item.amount_pi} π</span>
                  <span className="text-slate-500 ml-2">{item.memo}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-800">
                    {item.status}
                  </span>
                  {item.txid && (
                    <span className="font-mono text-[11px] text-slate-500 truncate max-w-[140px]">
                      {item.txid}
                    </span>
                  )}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
