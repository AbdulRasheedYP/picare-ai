const ROLE_CAPABILITIES = [
  {
    capability: 'View Dashboard & AI Triage',
    owner: true,
    admin: true,
    developer: true,
    viewer: true,
  },
  {
    capability: 'Resolve & Update Incidents',
    owner: true,
    admin: true,
    developer: true,
    viewer: false,
  },
  {
    capability: 'Manage Pro Plan & Pi Payments',
    owner: true,
    admin: true,
    developer: true,
    viewer: false,
  },
  {
    capability: 'Edit App Portal Settings',
    owner: true,
    admin: true,
    developer: false,
    viewer: false,
  },
  {
    capability: 'Invite & Manage Team Roles',
    owner: true,
    admin: true,
    developer: false,
    viewer: false,
  },
  {
    capability: 'Assign Admin Role',
    owner: true,
    admin: false,
    developer: false,
    viewer: false,
  },
];

function CheckCell({ allowed }) {
  return allowed ? (
    <span
      className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-emerald-100 text-[11px] font-bold text-emerald-700"
      aria-label="Allowed"
    >
      ✓
    </span>
  ) : (
    <span className="text-slate-300 text-xs" aria-label="Not permitted">
      —
    </span>
  );
}

export default function RolePermissionsMatrix() {
  return (
    <section className="ui-card p-5 space-y-3.5">
      <div>
        <h2 className="text-base font-bold text-slate-900">Role Permissions Matrix</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Server-enforced RBAC rules across every organization &amp; application.
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-slate-200 text-[11px] font-bold uppercase text-slate-500">
              <th className="py-2 pr-3">Permission</th>
              <th className="py-2 px-1.5 text-center">Owner</th>
              <th className="py-2 px-1.5 text-center">Admin</th>
              <th className="py-2 px-1.5 text-center">Dev</th>
              <th className="py-2 pl-1.5 text-center">Viewer</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {ROLE_CAPABILITIES.map((row) => (
              <tr key={row.capability}>
                <td className="py-2.5 pr-3 font-medium text-slate-700">{row.capability}</td>
                <td className="py-2.5 px-1.5 text-center">
                  <CheckCell allowed={row.owner} />
                </td>
                <td className="py-2.5 px-1.5 text-center">
                  <CheckCell allowed={row.admin} />
                </td>
                <td className="py-2.5 px-1.5 text-center">
                  <CheckCell allowed={row.developer} />
                </td>
                <td className="py-2.5 pl-1.5 text-center">
                  <CheckCell allowed={row.viewer} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
