import { useCallback, useEffect, useState } from 'react';
import { inviteOrgMember, listOrgMembers, updateMemberRole } from '../../api/tenancyApi';
import { ErrorBanner, LoadingState } from '../../components/EmptyState';

const ROLE_STYLE = {
  owner: 'bg-purple-100 text-purple-800 border-purple-200',
  admin: 'bg-indigo-100 text-indigo-800 border-indigo-200',
  developer: 'bg-brand-50 text-brand-700 border-brand-200',
  viewer: 'bg-slate-100 text-slate-700 border-slate-200',
};

export default function TeamMembersPanel({ organizationId, callerRole }) {
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [inviteUsername, setInviteUsername] = useState('');
  const [inviteRole, setInviteRole] = useState('developer');
  const [submitting, setSubmitting] = useState(false);

  const canManage = callerRole === 'owner' || callerRole === 'admin';

  const loadMembers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listOrgMembers(organizationId);
      setMembers(data);
    } catch (err) {
      setError(err.message || 'Unable to load organization members.');
    } finally {
      setLoading(false);
    }
  }, [organizationId]);

  useEffect(() => {
    loadMembers();
  }, [loadMembers]);

  const handleInvite = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await inviteOrgMember(organizationId, {
        pi_username: inviteUsername.trim(),
        role: inviteRole,
      });
      setMembers((prev) => [...prev, created]);
      setInviteUsername('');
    } catch (err) {
      setError(err.message || 'Unable to invite team member.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRoleChange = async (memberId, newRole) => {
    setError(null);
    try {
      const updated = await updateMemberRole(organizationId, memberId, newRole);
      setMembers((prev) => prev.map((m) => (m.id === memberId ? updated : m)));
    } catch (err) {
      setError(err.message || 'Unable to update member role.');
    }
  };

  if (loading) {
    return <LoadingState message="Loading team members..." />;
  }

  return (
    <section className="ui-card p-5 space-y-4">
      <div>
        <h2 className="text-base font-bold text-slate-900">Team Members &amp; Roles</h2>
        <p className="text-xs text-slate-600 mt-0.5">
          Invited Pioneers must sign in to PiCare AI at least once before joining.
        </p>
      </div>

      <ErrorBanner message={error} onRetry={loadMembers} />

      {canManage && (
        <form onSubmit={handleInvite} className="flex flex-wrap items-end gap-2">
          <div className="flex-1 min-w-[180px]">
            <label htmlFor="invite-username" className="block text-xs font-medium text-slate-700">
              Pi Username
            </label>
            <input
              id="invite-username"
              type="text"
              required
              minLength={2}
              placeholder="dev_sara"
              value={inviteUsername}
              onChange={(e) => setInviteUsername(e.target.value)}
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>

          <div>
            <label htmlFor="invite-role" className="block text-xs font-medium text-slate-700">
              Role
            </label>
            <select
              id="invite-role"
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              className="mt-1 min-h-[44px] rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm leading-snug"
            >
              <option value="developer">Developer</option>
              <option value="viewer">Viewer</option>
              {callerRole === 'owner' && <option value="admin">Admin</option>}
            </select>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="min-h-[44px] px-4 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-50"
          >
            {submitting ? 'Inviting...' : 'Invite'}
          </button>
        </form>
      )}

      <ul className="divide-y divide-slate-200">
        {members.map((member) => (
          <li key={member.id} className="py-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-bold uppercase text-slate-700">
                {member.pi_username?.[0] || 'P'}
              </span>
              <div className="min-w-0">
                <p className="text-sm font-mono font-semibold text-slate-900 truncate">
                  @{member.pi_username}
                </p>
                <span
                  className={`inline-flex mt-0.5 rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${
                    ROLE_STYLE[member.role] || ROLE_STYLE.viewer
                  }`}
                >
                  {member.role}
                </span>
              </div>
            </div>
            {canManage && member.role !== 'owner' && (
              <select
                aria-label={`Role for ${member.pi_username}`}
                value={member.role}
                onChange={(e) => handleRoleChange(member.id, e.target.value)}
                className="min-h-[40px] rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold leading-snug"
              >
                <option value="developer">Developer</option>
                <option value="viewer">Viewer</option>
                {callerRole === 'owner' && <option value="admin">Admin</option>}
              </select>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
