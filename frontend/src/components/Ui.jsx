import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  ChevronDown,
  ClipboardPlus,
  CreditCard,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  PanelLeftClose,
  PanelLeftOpen,
  Pill,
  Search,
  Settings,
  Stethoscope,
  Users,
  X,
} from "lucide-react";
import { Logo } from "./Logo";
import { useAuth } from "../context/AuthContext";
import { ROLES } from "../constants/roles";

const allRoles = ROLES;

const nav = [
  { label: "Dashboard", path: "/", icon: LayoutDashboard, roles: allRoles },
  {
    label: "Patients",
    path: "/patients",
    icon: Users,
    roles: ["Administrator", "Receptionist", "Nurse", "Clinician"],
  },
  { label: "Queue Management", path: "/queue", icon: Activity, roles: allRoles },
  {
    label: "Nursing / Triage",
    path: "/triage",
    icon: ClipboardPlus,
    roles: ["Administrator", "Nurse"],
  },
  {
    label: "Consultation",
    path: "/consultation",
    icon: Stethoscope,
    roles: ["Administrator", "Clinician"],
  },
  { label: "Pharmacy", path: "/pharmacy", icon: Pill, roles: ["Administrator", "Pharmacist"] },
  {
    label: "Billing",
    path: "/billing",
    icon: CreditCard,
    roles: ["Administrator", "Billing Officer"],
  },
  {
    label: "SMS Notifications",
    path: "/sms",
    icon: MessageSquareText,
    roles: ["Administrator", "Receptionist"],
  },
  { label: "Reports", path: "/reports", icon: FileText, roles: ["Administrator"] },
  { label: "Settings", path: "/settings", icon: Settings, roles: ["Administrator"] },
];

const titles = {
  "/": "Hospital Overview",
  "/patients": "Patient Management",
  "/queue": "Queue Management",
  "/triage": "Nursing & Triage",
  "/consultation": "Consultation",
  "/pharmacy": "Pharmacy",
  "/billing": "Billing & Payments",
  "/sms": "SMS Notifications",
  "/reports": "Reports & Analytics",
  "/settings": "Settings",
};

export function Layout() {
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [profile, setProfile] = useState(false);
  const { user, logout, switchRole } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  if (!user) return null;
  const visible = nav.filter((item) => item.roles.includes(user.role));

  const sidebar = (
    <div className="flex h-full flex-col bg-[#102F4D] text-white">
      <div
        className={`flex h-20 items-center border-b border-white/10 ${collapsed ? "justify-center px-3" : "justify-between px-5"}`}
      >
        <Logo compact={collapsed} />
        {!collapsed && (
          <button
            onClick={() => setDrawer(false)}
            className="rounded-lg p-2 text-slate-400 hover:bg-white/10 lg:hidden"
          >
            <X size={20} />
          </button>
        )}
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-5">
        {visible.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            onClick={() => setDrawer(false)}
            className={({ isActive }) =>
              `flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium transition ${isActive ? "bg-teal-500 text-white shadow-sm" : "text-slate-300 hover:bg-white/8 hover:text-white"} ${collapsed ? "justify-center" : ""}`
            }
            title={collapsed ? label : undefined}
          >
            <Icon size={19} />
            {!collapsed && <span>{label}</span>}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-white/10 p-3">
        <button
          onClick={() => {
            logout();
            navigate("/login");
          }}
          className={`flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-slate-300 transition hover:bg-white/8 hover:text-white ${collapsed ? "justify-center" : ""}`}
        >
          <LogOut size={19} />
          {!collapsed && "Logout"}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#F5F7FA]">
      <aside
        className={`fixed inset-y-0 left-0 z-40 hidden transition-all duration-200 lg:block ${collapsed ? "w-[76px]" : "w-[248px]"}`}
      >
        {sidebar}
      </aside>
      {drawer && (
        <>
          <button
            aria-label="Close menu"
            className="fixed inset-0 z-40 bg-slate-950/40 backdrop-blur-[2px] lg:hidden"
            onClick={() => setDrawer(false)}
          />
          <aside className="fixed inset-y-0 left-0 z-50 w-[280px] shadow-2xl lg:hidden">
            {sidebar}
          </aside>
        </>
      )}
      <div
        className={`transition-all duration-200 ${collapsed ? "lg:pl-[76px]" : "lg:pl-[248px]"}`}
      >
        <header className="sticky top-0 z-30 flex h-20 items-center border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <button
            onClick={() => setDrawer(true)}
            className="mr-3 rounded-lg p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
          >
            <Menu size={22} />
          </button>
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="mr-5 hidden rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:block"
          >
            {collapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
          </button>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              MediFlow / {titles[pathname]}
            </p>
            <h2 className="truncate text-lg font-bold text-slate-800">
              {titles[pathname] || "Workspace"}
            </h2>
          </div>
          <div className="hidden w-64 xl:block">
            <label className="relative">
              <Search
                className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                size={16}
              />
              <input
                placeholder="Search patients, invoices..."
                className="h-10 w-full rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm outline-none focus:border-teal-500 focus:bg-white"
              />
            </label>
          </div>
          <button className="relative ml-3 rounded-xl p-2.5 text-slate-500 hover:bg-slate-100">
            <Bell size={20} />
            <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-red-500 ring-2 ring-white" />
          </button>
          <div className="relative ml-2">
            <button
              onClick={() => setProfile(!profile)}
              className="flex items-center gap-3 rounded-xl p-1.5 hover:bg-slate-50"
            >
              <div className="grid h-9 w-9 place-items-center rounded-full bg-[#163A5F] text-xs font-bold text-white">
                {user.initials}
              </div>
              <div className="hidden text-left md:block">
                <p className="text-sm font-semibold text-slate-800">{user.name}</p>
                <p className="text-xs text-slate-500">{user.role}</p>
              </div>
              <ChevronDown size={15} className="hidden text-slate-400 md:block" />
            </button>
            {profile && (
              <div className="absolute right-0 top-12 w-64 rounded-xl border border-slate-200 bg-white p-2 shadow-xl">
                <p className="px-3 pb-2 pt-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Preview role
                </p>
                <select
                  value={user.role}
                  onChange={(event) => switchRole(event.target.value)}
                  className="mb-2 h-10 w-full rounded-lg border border-slate-200 px-2 text-sm"
                >
                  {allRoles.map((role) => (
                    <option key={role}>{role}</option>
                  ))}
                </select>
                <button
                  onClick={() => {
                    logout();
                    navigate("/login");
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50"
                >
                  <LogOut size={16} /> Sign out
                </button>
              </div>
            )}
          </div>
        </header>
        <main className="mx-auto max-w-[1600px] p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}