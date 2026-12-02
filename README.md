# 婚庆策划执行平台

策划师、新人、供应商三方协作完成婚礼方案的提案设计、预算审核、流程编排和现场执行调度，确保每个环节按时落地。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 婚礼方案 | `proposal` | 方案书 | 婚礼主题、场地类型、宾客规模 |
| 场地面审 | `venue` | 场地记录 | 场地名称、可用档期、容纳人数 |
| 供应商报价 | `vendor_quote` | 报价单 | 供应商名称、服务品类、单价明细 |
| 流程彩排 | `runway` | 彩排记录 | 彩排日期、参与人员、环节时长 |
| 费用管控 | `cost_control` | 支出记录 | 费用项目、预算额度、实际支出 |
| 宾客名册 | `guest_list` | 宾客信息 | 宾客姓名、关系分类、席位安排 |
| 仪式流程 | `ceremony_flow` | 流程环节 | 环节名称、预定时间、负责人选 |
| 餐饮桌次 | `catering` | 宴席方案 | 菜单套餐、桌数安排、忌口清单 |
| 布置工程 | `decoration` | 布置方案 | 设计效果、材料清单、搭建日期 |
| 礼服试穿 | `dress_fitting` | 试穿记录 | 礼服款式、尺码修改、试穿日期 |
| 妆发造型 | `makeup` | 造型方案 | 化妆师、发型设计、试妆日期 |
| 摄影录像 | `photo_video` | 拍摄计划 | 摄影师、拍摄清单、取景地点 |
| 演出节目 | `entertainment` | 节目单 | 节目类型、表演时长、演员名单 |
| 婚车调度 | `transport` | 车辆安排 | 车辆型号、司机安排、接送路线 |
| 应急预案 | `emergency` | 应急方案 | 风险场景、备选方案、联系人 |
| 排期统筹 | `rehearsal_schedule` | 时间节点 | 任务名称、开始时间、截止时间 |
| 合同管理 | `contract` | 服务合同 | 签约方、服务内容、合同金额 |
| 善后收尾 | `post_wedding` | 收尾记录 | 归还事项、结算金额、完成日期 |

## 成片补交流程（摄影录像 → 善后收尾）

婚礼当天的必交镜头按「婚礼编号 + 婚礼环节 + 必交镜头」验收，文件名只是线索：
两份同名文件若属于不同环节，不能互相补交。

1. **摄影录像 · 成片补交检索**：摄影负责人按婚礼环节、约定交片时段筛选，按欠交日期排序，
   勾选「只看缺片」定位每条必交镜头；离开片还有没有实际素材。
2. **获授权摄影组认领**：只有授权状态为「已授权」的摄影组能认领；认领时校验素材属于同一
   必交镜头、资格合格、未签收，并自动开立补交工单。
3. **善后收尾 · 成片补交工单**：按必交镜头开单后，把实际片段关联到工单；关联前可反复核对
   未解决工单（重复提交同一素材幂等，资格无效或跨环节只提示、不改变状态）。
4. **签收一次**：签收时锁定该片段，结算该必交镜头；同一缺片只保留一条已完结工单和一个
   可签收结果，另一位摄影师后到的成功上传仍留在素材库，并标注它还能补哪个环节。
   已被新人签收的片段不能被代班覆盖。

相关接口（固定路径，注册在通用资源路由之前）：

- `GET /api/photo_video/delivery-requirements?婚礼环节=&交片时段=&排序=asc&缺片=true`
- `GET /api/photo_video/footage`、`GET /api/photo_video/groups`
- `POST /api/photo_video/delivery-requirements/{id}/claim?素材编号=&摄影组=`
- `GET /api/post_wedding/orders`、`POST /api/post_wedding/orders?要求编号=&摄影组=`
- `POST /api/post_wedding/orders/{id}/link?素材编号=`
- `POST /api/post_wedding/orders/{id}/review`、`POST /api/post_wedding/orders/{id}/signoff?素材编号=&签收人=`

领域逻辑在 `backend/app/services/delivery_flow.py`（共享规则）与
`backend/app/services/supplement.py`（开单、关联、核对、签收）；两个模块页面分别是
`frontend/src/views/PhotoDeliveryView.vue` 和 `PostDeliveryView.vue`。

## 约定

- 除摄影录像、善后收尾的成片补交视图外，其余模块共享 `frontend/src/views/WorkbenchView.vue` 和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
