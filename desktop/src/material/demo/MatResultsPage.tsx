import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Table, type Column } from "../../components/ui/Table";
import { Drawer } from "../../components/ui/Drawer";
import { Tag } from "../../components/ui/Tag";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../components/ui/Toast";
import {
  AlertIcon,
  CheckIcon,
  DownloadIcon,
  EyeIcon,
  HistoryIcon,
  LinkIcon,
  PlusIcon,
  SearchIcon,
} from "../../components/ui/icons";
import { Crumbs, FileTypeBadge, NotWired } from "../../pages/material/parts";
import {
  EXPERIMENTS,
  EXP_STATUS_TONE,
  FILES,
  PRODUCTS,
  PROJECTS,
  RD_OWNERS,
  RESULTS,
  RESULT_TYPES,
  REVIEW_STATUS_TONE,
  filesOfResult,
  productName,
  projectName,
  type ResultItem,
} from "../../mock/material";

/* ============================================================================
 * 研发成果：成果归档与查阅
 * 不是文件夹页面，成果与产品、研发项目、试验记录、研发文件相互关联。
 * ========================================================================== */

const OWNERS = ["全部", ...RD_OWNERS];
const ALL = "全部";

export default function MatResultsPage() {
  const navigate = useNavigate();
  const [sp, setSp] = useSearchParams();
  const focusId = sp.get("ach");

  const [q, setQ] = useState("");
  const [productF, setProductF] = useState(ALL);
  const [projectF, setProjectF] = useState(ALL);
  const [typeF, setTypeF] = useState(ALL);
  const [ownerF, setOwnerF] = useState(ALL);
  const [reviewF, setReviewF] = useState(ALL);
  const [active, setActive] = useState<ResultItem | null>(
    RESULTS.find((r) => r.id === focusId) ?? null
  );
  const [versions, setVersions] = useState<ResultItem | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);
  const [confirmReview, setConfirmReview] = useState<{ item: ResultItem; action: "通过" | "驳回" } | null>(null);
  const [role] = useState<"member" | "admin">("admin");
  const canReview = role === "admin";

  const filtered = useMemo(
    () =>
      RESULTS.filter((r) => {
        const kw = q.trim().toLowerCase();
        return (
          (!kw || r.name.toLowerCase().includes(kw) || r.id.toLowerCase().includes(kw)) &&
          (productF === ALL || productName(r.productId) === productF) &&
          (projectF === ALL || r.projectId === projectF) &&
          (typeF === ALL || r.type === typeF) &&
          (ownerF === ALL || r.owner === ownerF) &&
          (reviewF === ALL || r.review === reviewF)
        );
      }),
    [q, productF, projectF, typeF, ownerF, reviewF]
  );

  const columns: Column<ResultItem>[] = [
    { key: "id", title: "成果编号", width: 120, sortable: true },
    { key: "name", title: "成果名称", width: 230, sortable: true, render: (r) => <span className="link">{r.name}</span> },
    { key: "productId", title: "所属产品", width: 180, render: (r) => productName(r.productId) },
    { key: "projectId", title: "关联项目", width: 180, render: (r) => projectName(r.projectId) },
    { key: "type", title: "成果类型", width: 110 },
    { key: "owner", title: "研发负责人", width: 96 },
    { key: "completedAt", title: "完成日期", width: 100, sortable: true },
    { key: "version", title: "当前版本", width: 86 },
    { key: "review", title: "审核状态", width: 92, render: (r) => <Tag tone={REVIEW_STATUS_TONE[r.review]}>{r.review}</Tag> },
  ];

  return (
    <div className="page">
      <Crumbs items={[{ label: "材料研发", onClick: () => navigate("/material/overview") }, { label: "研发成果" }]} />

      <div className="page__header">
        <div>
          <div className="page__title">研发成果</div>
          <div className="page__subtitle">
            已形成研发成果的归档与查阅 · 成果可关联到产品、研发项目、试验记录与研发文件（演示数据）
          </div>
        </div>
        <div className="toolbar">
          <button className="btn" onClick={() => toast.info("导出成果清单：接口预留")}>
            <DownloadIcon size={14} /> 导出清单
          </button>
          <button className="btn btn--primary" onClick={() => toast.info("新增研发成果：表单待接入后端")}>
            <PlusIcon size={14} /> 新增研发成果
          </button>
        </div>
      </div>

      <div className="card">
        <div className="toolbar">
          <input
            className="input input--search"
            placeholder="搜索成果名称 / 编号"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select className="select" value={productF} onChange={(e) => setProductF(e.target.value)}>
            <option value={ALL}>全部产品</option>
            {PRODUCTS.map((p) => (
              <option key={p.id}>{p.name}</option>
            ))}
          </select>
          <select className="select" value={projectF} onChange={(e) => setProjectF(e.target.value)}>
            <option value={ALL}>全部研发项目</option>
            {PROJECTS.filter((p) => productF === ALL || productName(p.productId) === productF).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <select className="select" value={typeF} onChange={(e) => setTypeF(e.target.value)}>
            {[ALL, ...RESULT_TYPES].map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <select className="select" value={ownerF} onChange={(e) => setOwnerF(e.target.value)}>
            {OWNERS.map((o) => (
              <option key={o}>{o}</option>
            ))}
          </select>
          <select className="select" value={reviewF} onChange={(e) => setReviewF(e.target.value)}>
            {[ALL, "草稿", "待审核", "已通过", "已驳回"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <button
            className="btn"
            onClick={() => {
              setQ("");
              setProductF(ALL);
              setProjectF(ALL);
              setTypeF(ALL);
              setOwnerF(ALL);
              setReviewF(ALL);
            }}
          >
            重置
          </button>
          <span className="toolbar__spacer" />
          <span className="toolbar__meta">共 {filtered.length} 项</span>
        </div>
      </div>

      <div className="card" style={{ padding: 0 }}>
        <Table<ResultItem>
          columns={columns}
          data={filtered}
          rowKey={(r) => r.id}
          onRowClick={(r) => {
            setActive(r);
            setSp({ ach: r.id });
          }}
          pageSize={10}
          resizable
          emptyTitle="没有匹配的研发成果"
          emptyDesc="调整筛选条件，或点击「新增研发成果」归档新的成果"
        />
      </div>

      <NotWired text="成果的审核流、版本归档与 PDF 导出均需后端服务支持。" />

      {/* ================= 成果详情抽屉 ================= */}
      <Drawer
        open={!!active}
        title={
          active ? (
            <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
              {active.name}
              <Tag tone={REVIEW_STATUS_TONE[active.review]}>{active.review}</Tag>
            </span>
          ) : (
            ""
          )
        }
        width={620}
        onClose={() => {
          setActive(null);
          setSp({});
        }}
        footer={
          <>
            <button className="btn" onClick={() => navigate(`/material/products?product=${active?.productId ?? ""}`)}>
              查看所属产品
            </button>
            {canReview ? (
              <>
                <button className="btn" onClick={() => active && setConfirmReview({ item: active, action: "驳回" })}>
                  驳回
                </button>
                <button
                  className="btn btn--primary"
                  onClick={() => active && setConfirmReview({ item: active, action: "通过" })}
                >
                  <CheckIcon size={14} /> 审核通过
                </button>
              </>
            ) : (
              <span className="perm-tip">
                <AlertIcon size={12} /> 仅管理员可执行审核（演示权限状态）
              </span>
            )}
          </>
        }
      >
        {active && <ResultBody item={active} onOpenVersions={() => setVersions(active)} onAudit={() => setAuditOpen(true)} />}
      </Drawer>

      {/* ================= 版本历史 ================= */}
      <Drawer
        open={!!versions}
        title="成果版本历史"
        width={500}
        onClose={() => setVersions(null)}
        footer={
          <>
            <button className="btn" onClick={() => setVersions(null)}>
              关闭
            </button>
            <button className="btn btn--primary" onClick={() => toast.info("上传新版本：版本服务待接入")}>
              上传新版本
            </button>
          </>
        }
      >
        {versions && (
          <>
            <div className="rolebar" style={{ marginBottom: 12 }}>
              <strong>当前版本：</strong>
              <span>
                {versions.version}（更新于 {versions.completedAt}）
              </span>
            </div>
            <div className="timeline">
              {versions.versions.map((v) => (
                <div key={v.version} className="timeline__item timeline__item--ok">
                  <div className="timeline__time">
                    {v.date} · {v.owner}
                  </div>
                  <div className="timeline__text">
                    {v.version} — {v.note}
                  </div>
                  <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                    <button className="btn btn--sm" onClick={() => toast.info(`查看 ${v.version}：待接入`)}>
                      查看此版本
                    </button>
                    <button className="btn btn--sm" onClick={() => toast.info("版本对比：待接入")}>
                      对比当前版本
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <NotWired text="版本差异对比与回滚由后端版本服务实现。" />
          </>
        )}
      </Drawer>

      {/* ================= 审核记录 ================= */}
      <Modal open={auditOpen} title="审核记录" width={520} onClose={() => setAuditOpen(false)}>
        {active && (
          <div className="timeline">
            <div className="timeline__item timeline__item--warn">
              <div className="timeline__time">2026-10-15 · 陈立群</div>
              <div className="timeline__text">提交审核，等待技术与知识产权双重确认</div>
            </div>
            <div className="timeline__item timeline__item--ok">
              <div className="timeline__time">2026-10-14 · 陈立群</div>
              <div className="timeline__text">补充实施例数据，版本更新至 {active.version}</div>
            </div>
            <div className="timeline__item">
              <div className="timeline__time">2026-10-10 · {active.owner}</div>
              <div className="timeline__text">创建成果记录</div>
            </div>
          </div>
        )}
        <div className="mat-note">审核记录为演示数据，真实审核流水由后端记录。</div>
      </Modal>

      {/* ================= 审核确认 ================= */}
      <Modal
        open={!!confirmReview}
        title={confirmReview?.action === "通过" ? "确认审核通过" : "确认驳回成果"}
        danger={confirmReview?.action === "驳回"}
        confirmText={confirmReview?.action === "通过" ? "确认通过" : "确认驳回"}
        onClose={() => setConfirmReview(null)}
        onConfirm={() => {
          setConfirmReview(null);
          toast.success(`演示环境未执行真实审核操作（${confirmReview?.action}）`);
        }}
      >
        <p style={{ margin: 0, fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)" }}>
          {confirmReview?.action === "通过"
            ? "审核通过后成果将标记为「已通过」，可作为正式版本对外引用。"
            : "驳回后成果需补充材料并重新提交，请说明驳回原因。"}
        </p>
      </Modal>
    </div>
  );
}

/** 成果详情主体 */
function ResultBody({
  item,
  onOpenVersions,
  onAudit,
}: {
  item: ResultItem;
  onOpenVersions: () => void;
  onAudit: () => void;
}) {
  const relatedExps = EXPERIMENTS.filter((e) => item.expIds.includes(e.id));
  const relatedFiles = FILES.filter((f) => filesOfResult(item.id).some((x) => x.id === f.id));
  const fileLinks = item.files;

  return (
    <>
      {/* 面包屑式关联跳转 */}
      <div className="crumbs" style={{ marginBottom: 12 }}>
        <span className="crumbs__item crumbs__item--static">材料研发</span>
        <span className="crumbs__sep">/</span>
        <span className="crumbs__item crumbs__item--static">研发成果</span>
        <span className="crumbs__sep">/</span>
        <span className="crumbs__item crumbs__item--static">{productName(item.productId)}</span>
        <span className="crumbs__sep">/</span>
        <span className="crumbs__item crumbs__item--static">{item.name}</span>
      </div>

      <div className="mat-fields">
        {[
          ["成果编号", item.id],
          ["成果类型", item.type],
          ["所属产品", productName(item.productId)],
          ["关联项目", projectName(item.projectId)],
          ["研发负责人", item.owner],
          ["完成日期", item.completedAt],
          ["当前版本", item.version],
          ["审核状态", item.review],
        ].map(([k, v]) => (
          <div key={k} className="mat-fields__item">
            <span className="mat-fields__label">{k}</span>
            <span className="mat-fields__value">{v}</span>
          </div>
        ))}
        <div className="mat-fields__item mat-fields__item--full">
          <span className="mat-fields__label">成果简介</span>
          <span className="mat-fields__value">{item.intro}</span>
        </div>
      </div>

      <div className="mat-section">
        <div className="mat-section__title">研发背景</div>
        <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)", lineHeight: 1.7 }}>
          {item.background}
        </div>
      </div>

      <div className="mat-section">
        <div className="mat-section__title">
          <span>关键技术指标</span>
          <small>{item.metrics.length} 项</small>
        </div>
        <div className="edit-table-wrap">
          <table className="edit-table">
            <thead>
              <tr>
                <th style={{ width: 210 }}>指标项</th>
                <th style={{ width: 90 }}>单位</th>
                <th>指标值</th>
              </tr>
            </thead>
            <tbody>
              {item.metrics.map((m) => (
                <tr key={m.key}>
                  <td>{m.name}</td>
                  <td>{m.unit || "—"}</td>
                  <td>{m.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="mat-section">
        <div className="mat-section__title">
          <span>对应试验记录</span>
          <small>{relatedExps.length} 条</small>
        </div>
        {relatedExps.length === 0 ? (
          <div className="mat-note">暂未关联试验记录。</div>
        ) : (
          relatedExps.map((e) => (
            <div key={e.id} className="mat-item">
              <div className="mat-item__head">
                <span className="mat-item__name">{e.name}</span>
                <Tag tone={EXP_STATUS_TONE[e.status]}>{e.status}</Tag>
              </div>
              <span className="mat-item__line">
                {e.id} · {e.type} · {e.date} · {e.owner}
              </span>
            </div>
          ))
        )}
      </div>

      <div className="mat-section">
        <div className="mat-section__title">
          <span>关联研发文件</span>
          <small>{fileLinks.length} 个</small>
        </div>
        {fileLinks.length === 0 ? (
          <div className="mat-note">暂未关联文件。</div>
        ) : (
          fileLinks.map((f, i) => (
            <div key={i} className="att-row">
              <FileTypeBadge type={f.type} size={24} />
              <span className="att-row__name">{f.name}</span>
              <span className="att-row__meta">{f.size}</span>
              <button className="btn btn--sm" onClick={() => toast.info("打开文件：文件服务待接入")}>
                <EyeIcon size={13} /> 打开
              </button>
            </div>
          ))
        )}
        {relatedFiles.length > 0 && (
          <div className="mat-note">
            <LinkIcon size={12} /> 另有 {relatedFiles.length} 个文件已通过产品 / 项目关系间接关联
          </div>
        )}
      </div>

      <div className="mat-section">
        <div className="mat-section__title">
          <span>成果版本</span>
          <small>{item.version}</small>
        </div>
        <div className="ws__ops">
          <button className="btn btn--sm" onClick={onOpenVersions}>
            <HistoryIcon size={13} /> 查看版本历史（{item.versions.length}）
          </button>
          <button className="btn btn--sm" onClick={onAudit}>
            <SearchIcon size={13} /> 查看审核记录
          </button>
        </div>
      </div>

      {item.note && (
        <div className="mat-section">
          <div className="mat-section__title">相关备注</div>
          <div style={{ fontSize: "var(--font-size-sm)", color: "var(--color-text-secondary)", lineHeight: 1.7 }}>
            {item.note}
          </div>
        </div>
      )}
    </>
  );
}
