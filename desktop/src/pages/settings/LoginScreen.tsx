import { useState } from "react";
import { EyeIcon, CloseIcon } from "../../components/ui/icons";
import "./settings.css";

const REMEMBER_KEY = "verdantrock:d1-demo:alias";

interface LoginScreenProps {
  onSuccess: () => void;
}

/**
 * 员工登录界面（演示）。
 * ⚠️ 当前为界面原型：不校验真实凭据、不存储密码。
 * 正式环境应接入企业认证服务（OAuth/AD/账号体系），由后端完成鉴权。
 */
export function LoginScreen({ onSuccess }: LoginScreenProps) {
  const [account, setAccount] = useState(() => localStorage.getItem(REMEMBER_KEY) ?? "");
  const [password, setPassword] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [remember, setRemember] = useState(() => !!localStorage.getItem(REMEMBER_KEY));
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = () => {
    if (!account.trim()) return setError("请输入员工账号");
    if (!password) return setError("请输入密码");
    setError("");
    setLoading(true);
    // 演示：模拟请求耗时后直接通过；真实环境调用认证接口
    setTimeout(() => {
      setLoading(false);
      if (remember) localStorage.setItem(REMEMBER_KEY, account.trim());
      else localStorage.removeItem(REMEMBER_KEY);
      onSuccess();
    }, 500);
  };

  return (
    <div className="login">
      <div className="login__card">
        <div className="login__brand">绿磐科技</div>
        <div className="login__sub">企业运营工作台 · 隔离演示</div>

        <div className="field" style={{ marginTop: 24 }}>
          <label className="field__label">员工账号</label>
          <input
            className="input"
            style={{ height: 36 }}
            placeholder="演示昵称，请勿输入企业凭据"
            value={account}
            autoFocus
            onChange={(e) => setAccount(e.target.value)}
          />
        </div>
        <div className="field">
          <label className="field__label">密码</label>
          <div style={{ position: "relative" }}>
            <input
              className="input"
              style={{ height: 36, width: "100%", paddingRight: 36 }}
              type={showPwd ? "text" : "password"}
              placeholder="任意演示口令，请勿输入真实密码"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && submit()}
            />
            <button
              className="btn btn--icon"
              style={{ position: "absolute", right: 2, top: 3, border: "none" }}
              onClick={() => setShowPwd(!showPwd)}
              aria-label={showPwd ? "隐藏密码" : "显示密码"}
            >
              {showPwd ? <CloseIcon size={14} /> : <EyeIcon size={14} />}
            </button>
          </div>
        </div>

        {error && <div className="login__error">{error}</div>}

        <label className="login__remember">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          记住账号
        </label>

        <button
          className="btn btn--primary"
          style={{ width: "100%", height: 36, justifyContent: "center", marginTop: 12 }}
          disabled={loading}
          onClick={submit}
        >
          {loading ? "进入演示…" : "进入隔离演示"}
        </button>

        <div className="login__note">仅演示进入，不是员工认证。D1.3隔离API身份由受信宿主提供；此口令不保存、不发送，请勿输入真实凭据。</div>
      </div>
    </div>
  );
}
