import { useState } from "react";
import { Tag } from "../../components/ui/Tag";
import { Table, type Column } from "../../components/ui/Table";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../components/ui/Toast";
import { AlertIcon, PlusIcon } from "../../components/ui/icons";
import { signOut } from "../../utils/prefs";

interface Employee {
  id: string;
  name: string;
  account: string;
  dept: string;
  role: "管理员" | "普通员工";
  modules: string;
  status: "启用" | "停用";
}

/** 演示员工数据（接口预留，正式环境由后端返回并按角色过滤） */
const MOCK_EMPLOYEES: Employee[] = [
  { id: "EMP-001", name: "Chenkai", account: "chenkai", dept: "商务部", role: "管理员", modules: "全部模块", status: "启用" },
  { id: "EMP-002", name: "林晓芸", account: "linxy", dept: "商务部", role: "普通员工", modules: "线索采集、客户管理", status: "启用" },
  { id: "EMP-003", name: "王志恒", account: "wangzh", dept: "研发部", role: "普通员工", modules: "材料研发", status: "启用" },
  { id: "EMP-004", name: "周敏", account: "zhoumin", dept: "商务部", role: "普通员工", modules: "客户管理", status: "停用" },
];

/** 账户与安全：个人资料 + 账户安全 + 员工账户管理（管理员） */
export default function AccountPage() {
  const [editOpen, setEditOpen] = useState(false);
  const [pwdOpen, setPwdOpen] = useState(false);
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [employees, setEmployees] = useState<Employee[]>(MOCK_EMPLOYEES);
  const [pwd, setPwd] = useState({ old: "", next: "", confirm: "" });

  const submitPwd = () => {
    if (!pwd.old) return toast.error("请输入当前密码");
    if (pwd.next.length < 8) return toast.error("新密码至少 8 位");
    if (pwd.next !== pwd.confirm) return toast.error("两次输入的新密码不一致");
    setPwdOpen(false);
    setPwd({ old: "", next: "", confirm: "" });
    toast.success("密码已修改，下次登录生效（演示）");
  };

  const empColumns: Column<Employee>[] = [
    { key: "name", title: "姓名", width: 110, sortable: true },
    { key: "account", title: "账号", width: 100 },
    { key: "dept", title: "部门", width: 90 },
    {
      key: "role",
      title: "角色",
      width: 96,
      render: (e) => <Tag tone={e.role === "管理员" ? "primary" : "neutral"}>{e.role}</Tag>,
    },
    { key: "modules", title: "可访问模块", width: 180 },
    {
      key: "status",
      title: "状态",
      width: 80,
      render: (e) => <Tag tone={e.status === "启用" ? "success" : "neutral"}>{e.status}</Tag>,
    },
    {
      key: "actions",
      title: "操作",
      width: 110,
      render: (e) => (
        <div style={{ display: "flex", gap: 4 }}>
          <button className="btn btn--text btn--sm" onClick={() => toast.info(`编辑「${e.name}」的权限（接口预留）`)}>
            权限
          </button>
          <button
            className="btn btn--text btn--sm"
            style={e.status === "启用" ? { color: "var(--color-danger)" } : undefined}
            onClick={() => {
              setEmployees((es) =>
                es.map((x) => (x.id === e.id ? { ...x, status: x.status === "启用" ? "停用" : "启用" } : x))
              );
              toast.success(`已${e.status === "启用" ? "停用" : "启用"}「${e.name}」（演示）`);
            }}
          >
            {e.status === "启用" ? "停用" : "启用"}
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="settings-page">
      <div>
        <div className="settings-page__title">账户与安全</div>
        <div className="settings-page__desc">Mock 演示身份，未认证；资料、安全与员工管理均未接入后台</div>
      </div>

      {/* 个人资料 */}
      <div className="profile-card">
        <div className="profile-card__avatar">C</div>
        <div className="profile-card__info">
          <div className="profile-card__name">
            Chenkai <Tag tone="primary">管理员</Tag>
          </div>
          <div className="profile-card__meta">
            <span>账号：chenkai</span>
            <span>商务部 · 商务与技术支持</span>
            <span>chenkai@greenrock.example</span>
            <span>+65 9123 4567</span>
          </div>
        </div>
        <button className="btn" onClick={() => setEditOpen(true)}>编辑资料</button>
      </div>

      {/* 账户安全 */}
      <div className="setting-group">
        <div className="setting-group__title">账户安全</div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">登录密码</div>
            <div className="setting-row__desc">定期修改密码可提升账户安全性</div>
          </div>
          <div className="setting-row__control">
            <button className="btn" onClick={() => setPwdOpen(true)}>修改密码</button>
          </div>
        </div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">当前登录状态</div>
            <div className="setting-row__desc">最近登录：今天 08:42 · Windows 11 · 新加坡</div>
          </div>
          <div className="setting-row__control">
            <Tag tone="neutral"><span className="tag__dot" />演示身份</Tag>
          </div>
        </div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">已登录设备</div>
            <div className="setting-row__desc">本机（当前）· 另一台 Windows 设备（3 天前活跃）</div>
          </div>
          <div className="setting-row__control">
            <button className="btn" onClick={() => toast.warning("已下线其他设备的会话（演示）")}>
              下线其他设备
            </button>
          </div>
        </div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">双重验证</div>
            <div className="setting-row__desc">需要认证服务支持，当前版本预留入口</div>
          </div>
          <div className="setting-row__control">
            <Tag tone="neutral">未启用</Tag>
            <button className="btn" onClick={() => toast.info("双重验证将在接入企业认证服务后开放")}>
              了解
            </button>
          </div>
        </div>
        <div className="setting-row">
          <div className="setting-row__main">
            <div className="setting-row__name">退出当前账户</div>
            <div className="setting-row__desc">退出后需要重新登录才能使用软件</div>
          </div>
          <div className="setting-row__control">
            <button className="btn btn--danger" onClick={() => setLogoutOpen(true)}>退出登录</button>
          </div>
        </div>
      </div>

      {/* 员工账户管理（管理员） */}
      <div className="setting-group">
        <div className="setting-group__title" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          员工账户管理
          <button className="btn btn--primary btn--sm" onClick={() => setInviteOpen(true)}>
            <PlusIcon size={13} /> 邀请员工
          </button>
        </div>
        <div className="setting-group__desc">
          仅管理员可见。权限校验必须由服务端完成，此处为界面演示与接口预留。
        </div>
        <div style={{ padding: "8px 0" }}>
          <div className="admin-note">
            <AlertIcon size={14} />
            演示数据 · 正式环境普通员工不可见此区域，且所有操作需后端鉴权
          </div>
        </div>
        <div style={{ paddingBottom: 12 }}>
          <Table columns={empColumns} data={employees} rowKey={(e) => e.id} />
        </div>
      </div>

      {/* 编辑资料 */}
      <Modal open={editOpen} title="编辑个人资料" onClose={() => setEditOpen(false)}
        onConfirm={() => { setEditOpen(false); toast.success("个人资料已保存（演示）"); }} confirmText="保存">
        <div className="field">
          <label className="field__label">姓名</label>
          <input className="input" defaultValue="Chenkai" />
        </div>
        <div className="field">
          <label className="field__label">联系方式</label>
          <input className="input" defaultValue="+65 9123 4567" />
        </div>
        <div className="field">
          <label className="field__label">企业邮箱</label>
          <input className="input" defaultValue="chenkai@greenrock.example" />
        </div>
        <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-tertiary)" }}>
          账号、部门与角色由企业管理员统一管理，如需变更请联系管理员。
        </div>
      </Modal>

      {/* 修改密码 */}
      <Modal open={pwdOpen} title="修改登录密码" onClose={() => setPwdOpen(false)} onConfirm={submitPwd} confirmText="确认修改">
        <div className="field">
          <label className="field__label"><b>*</b>当前密码</label>
          <input className="input" type="password" value={pwd.old} onChange={(e) => setPwd({ ...pwd, old: e.target.value })} />
        </div>
        <div className="field">
          <label className="field__label"><b>*</b>新密码（至少 8 位）</label>
          <input className="input" type="password" value={pwd.next} onChange={(e) => setPwd({ ...pwd, next: e.target.value })} />
        </div>
        <div className="field">
          <label className="field__label"><b>*</b>确认新密码</label>
          <input className="input" type="password" value={pwd.confirm} onChange={(e) => setPwd({ ...pwd, confirm: e.target.value })} />
        </div>
      </Modal>

      {/* 退出登录确认 */}
      <Modal open={logoutOpen} title="退出登录" danger confirmText="退出登录"
        onClose={() => setLogoutOpen(false)}
        onConfirm={() => { setLogoutOpen(false); signOut(); }}>
        <p style={{ fontSize: "var(--font-size-md)", lineHeight: 1.7 }}>
          确定退出当前账户吗？退出后未保存的输入将丢失。
        </p>
      </Modal>

      {/* 邀请员工 */}
      <Modal open={inviteOpen} title="邀请员工" onClose={() => setInviteOpen(false)}
        onConfirm={() => { setInviteOpen(false); toast.success("邀请邮件已发送（演示，接口预留）"); }} confirmText="发送邀请">
        <div className="field">
          <label className="field__label"><b>*</b>员工姓名</label>
          <input className="input" placeholder="请输入姓名" />
        </div>
        <div className="field">
          <label className="field__label"><b>*</b>企业邮箱</label>
          <input className="input" placeholder="name@greenrock.example" />
        </div>
        <div className="field">
          <label className="field__label">角色</label>
          <select className="select"><option>普通员工</option><option>管理员</option></select>
        </div>
        <div className="field">
          <label className="field__label">可访问模块</label>
          <select className="select" multiple size={4} style={{ height: "auto" }}>
            <option>工作台</option><option>线索采集</option><option>客户管理</option><option>材料研发</option>
          </select>
        </div>
      </Modal>
    </div>
  );
}
