# 实验室仪器预约与校准管理系统 (MVP)

基于 Python 3.12 + Django 5 + Django REST Framework + PostgreSQL 的实验室仪器预约与校准管理系统 MVP 版本。

## 核心功能

1. **实验员预约仪器**：选择可用仪器和时间段创建预约
2. **时间冲突检测**：系统检查仪器可用、时间段不冲突
3. **校准到期限制**：校准到期的仪器无法预约
4. **使用记录**：开始和结束使用，生成 usage_record
5. **校准管理**：管理员执行校准后恢复可预约

## 技术栈

- **后端**: Python 3.12, Django 5.0.1, Django REST Framework 3.14.0
- **认证**: JWT (djangorestframework-simplejwt)
- **数据库**: PostgreSQL 15
- **部署**: 单 Dockerfile 部署

## 数据表设计 (6张)

1. **user**: 用户表（实验员、仪器管理员角色）
2. **instrument**: 仪器表（状态：可用/使用中/校准到期/维护中）
3. **reservation**: 预约表（时间段、状态、用户关联）
4. **usage_record**: 使用记录表（开始/结束时间、时长）
5. **calibration_plan**: 校准计划表（计划/执行日期、证书号）
6. **audit_log**: 审计日志表（操作记录、IP地址）

## API 端点 (12个)

| 端点 | 方法 | 说明 | 权限 |
|------|------|------|------|
| `/api/auth/login/` | POST | 登录 (JWT) | 公开 |
| `/api/instruments/` | GET | 仪器列表 | 登录用户 |
| `/api/instruments/{id}/` | GET | 仪器详情 | 登录用户 |
| `/api/reservations/` | POST | 创建预约 | 登录用户 |
| `/api/reservations/` | GET | 预约列表 | 登录用户 |
| `/api/reservations/{id}/cancel/` | POST | 取消预约 | 预约者/管理员 |
| `/api/reservations/{id}/start_usage/` | POST | 开始使用 | 预约者/管理员 |
| `/api/reservations/{id}/end_usage/` | POST | 结束使用 | 预约者/管理员 |
| `/api/calibration-plans/` | GET | 校准计划列表 | 登录用户 |
| `/api/calibration-plans/{id}/perform_calibration/` | POST | 执行校准 | 仪器管理员 |
| `/api/calibration-plans/check_calibration_due/` | POST | 手动检查校准到期 | 仪器管理员 |
| `/api/audit-logs/` | GET | 审计日志列表 | 仪器管理员 |

## 快速开始

### 1. 首次启动（自动完成所有初始化）

```bash
# 进入项目目录
cd /Users/wen/workspace/字节项目/docker-question/091_lab-instrument-booking-calibration-system

# 构建镜像
docker build -t lab-instrument-booking .

# 运行容器（使用端口 18091）
docker rm -f docker-question-091 2>/dev/null || true
docker run -d -p 18091:8000 --name docker-question-091 lab-instrument-booking
```

首次启动时，`entrypoint.sh` 脚本会自动按顺序执行：

1. **启动 PostgreSQL 服务** - 启动内置的 PostgreSQL 15
2. **创建数据库和用户** - 创建 `lab_instrument` 数据库和 `lab_user` 用户
3. **等待数据库准备就绪** - 确保 PostgreSQL 完全启动
4. **执行数据库迁移** - 自动运行 `migrate`，创建 6 张表：
   - `user` - 用户表
   - `instrument` - 仪器表
   - `reservation` - 预约表
   - `usage_record` - 使用记录表
   - `calibration_plan` - 校准计划表
   - `audit_log` - 审计日志表
5. **初始化种子数据** - 自动运行 `seed_data`，创建：
   - 实验员账号: `lab_user` / `lab123`
   - 管理员账号: `instrument_admin` / `admin123`
   - 两台仪器: HPLC 和 GC
   - 对应的校准计划
6. **启动 Django 开发服务器** - 在端口 8000 启动服务

### 2. 查看启动日志

```bash
# 实时查看日志，确认初始化完成
docker logs -f docker-question-091
```

### 3. 测试账号

- **实验员**: `lab_user` / `lab123`
- **仪器管理员**: `instrument_admin` / `admin123`

### 4. 验证核心流程

#### 步骤 1: 登录获取 Token

```bash
# 实验员登录
curl -X POST http://127.0.0.1:18091/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"lab_user","password":"lab123"}'

# 管理员登录
curl -X POST http://127.0.0.1:18091/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username":"instrument_admin","password":"admin123"}'
```

#### 步骤 2: 获取仪器列表

```bash
# 使用返回的 access token
curl -X GET http://127.0.0.1:18091/api/instruments/ \
  -H "Authorization: Bearer <your_access_token>"
```

#### 步骤 3: 创建预约

```bash
# 获取仪器ID后，创建预约（时间需为未来时间）
curl -X POST http://127.0.0.1:18091/api/reservations/ \
  -H "Authorization: Bearer <your_access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "instrument": "<instrument_uuid>",
    "start_time": "2026-05-03T10:00:00",
    "end_time": "2026-05-03T12:00:00",
    "purpose": "HPLC 含量测定"
  }'
```

#### 步骤 4: 验证时间段冲突

尝试在同一时间段创建第二个预约，应该会被拒绝。

#### 步骤 5: 开始使用

```bash
# 注意：start_time 需要已经到达（如果是现在的时间）
# 或者修改预约时间为过去时间进行测试
curl -X POST http://127.0.0.1:18091/api/reservations/<reservation_id>/start_usage/ \
  -H "Authorization: Bearer <your_access_token>"
```

#### 步骤 6: 结束使用

```bash
curl -X POST http://127.0.0.1:18091/api/reservations/<reservation_id>/end_usage/ \
  -H "Authorization: Bearer <your_access_token>" \
  -H "Content-Type: application/json" \
  -d '{"notes": "样品分析完成，数据正常"}'
```

#### 步骤 7: 触发校准到期测试

为了测试校准到期功能，可以手动修改数据库中仪器的 `next_calibration_date` 为过去日期，然后调用检查接口：

```bash
# 管理员检查校准到期
curl -X POST http://127.0.0.1:18091/api/calibration-plans/check_calibration_due/ \
  -H "Authorization: Bearer <admin_access_token>"
```

校准到期后，尝试为该仪器创建预约会被拒绝。

#### 步骤 8: 执行校准恢复可用

```bash
# 获取校准计划ID
curl -X GET http://127.0.0.1:18091/api/calibration-plans/ \
  -H "Authorization: Bearer <admin_access_token>"

# 执行校准
curl -X POST http://127.0.0.1:18091/api/calibration-plans/<plan_id>/perform_calibration/ \
  -H "Authorization: Bearer <admin_access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "notes": "校准完成，各项指标符合要求",
    "certificate_number": "CAL-2026-001"
  }'
```

执行校准后，仪器状态恢复为可用，可以继续预约。

### 管理命令

```bash
# 手动检查校准到期（在容器内执行）
docker exec docker-question-091 python manage.py check_calibration

# 重新生成种子数据
docker exec docker-question-091 python manage.py seed_data

# 运行测试
docker exec docker-question-091 python manage.py test

# 验证 git 状态
docker exec docker-question-091 git status --short
```

## 企业级特性

### 1. 资源并发锁定
- 预约创建时使用数据库事务 (`transaction.atomic`)
- 使用 `select_for_update()` 锁定仪器行，防止并发冲突
- 数据库层面的唯一约束 `unique_active_reservation`

### 2. 校准到期定时检查
- API 接口: `POST /api/calibration-plans/check_calibration_due/`
- 管理命令: `python manage.py check_calibration`
- 每次查询仪器列表时自动检查校准到期

## 项目结构

```
091_lab-instrument-booking-calibration-system/
├── Dockerfile              # Docker 镜像配置
├── entrypoint.sh           # 启动入口脚本
├── requirements.txt        # Python 依赖
├── manage.py               # Django 管理脚本
├── README.md               # 项目说明文档
├── API_EXAMPLES.md         # API 接口示例
├── lab_instrument/         # 项目配置
│   ├── settings.py         # 项目设置
│   ├── urls.py             # 路由配置
│   └── wsgi.py
└── instruments/            # 核心应用
    ├── models.py           # 6个数据模型
    ├── views.py            # API 视图
    ├── serializers.py      # 序列化器
    ├── permissions.py      # 权限控制
    ├── urls.py             # 应用路由
    ├── migrations/         # 数据库迁移
    │   └── 0001_initial.py
    └── management/         # 管理命令
        └── commands/
            ├── seed_data.py      # 种子数据
            └── check_calibration.py  # 校准检查
```

## 状态说明

### 仪器状态
| 状态值 | 状态名 | 说明 |
|--------|--------|------|
| `available` | 可用 | 仪器正常，可预约 |
| `in_use` | 使用中 | 仪器正在被使用 |
| `calibration_due` | 校准到期 | 校准已过期，无法预约 |
| `maintenance` | 维护中 | 仪器维护中 |

### 预约状态
| 状态值 | 状态名 | 说明 |
|--------|--------|------|
| `pending` | 待确认 | 预约待确认 |
| `confirmed` | 已确认 | 预约已确认 |
| `in_progress` | 进行中 | 正在使用 |
| `completed` | 已完成 | 使用已结束 |
| `cancelled` | 已取消 | 预约已取消 |

### 校准计划状态
| 状态值 | 状态名 | 说明 |
|--------|--------|------|
| `scheduled` | 已计划 | 校准已排期 |
| `in_progress` | 进行中 | 正在校准 |
| `completed` | 已完成 | 校准完成 |
| `overdue` | 已逾期 | 校准已逾期 |
