# API 接口示例

本文档提供了完整的 API 调用示例，用于验证核心业务流程。

## 基础信息

- **Base URL**: `http://127.0.0.1:18091`
- **认证方式**: JWT Bearer Token
- **Content-Type**: `application/json`

---

## 1. 登录接口

### 实验员登录
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "lab_user",
    "password": "lab123"
  }'
```

**响应示例:**
```json
{
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "access": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "user": {
    "id": 1,
    "username": "lab_user",
    "email": "lab_user@example.com",
    "role": "lab_user",
    "department": "QC实验室",
    "first_name": "实验",
    "last_name": "员"
  }
}
```

### 仪器管理员登录
```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "instrument_admin",
    "password": "admin123"
  }'
```

---

## 2. 仪器管理

### 获取仪器列表
```bash
curl -X GET http://localhost:8000/api/instruments/ \
  -H "Authorization: Bearer <your_access_token>"
```

**响应示例:**
```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "高效液相色谱仪 (HPLC)",
      "serial_number": "HPLC-001",
      "model": "Agilent 1260 Infinity II",
      "manufacturer": "Agilent Technologies",
      "status": "available",
      "description": "用于药品含量测定、杂质检测等QC分析",
      "location": "QC实验室-A区",
      "calibration_interval_days": 180,
      "last_calibration_date": "2026-02-01",
      "next_calibration_date": "2026-07-31",
      "is_available": true,
      "calibration_status": "normal",
      "created_at": "2026-05-02T10:00:00Z",
      "updated_at": "2026-05-02T10:00:00Z"
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440001",
      "name": "气相色谱仪 (GC)",
      "serial_number": "GC-001",
      "model": "Shimadzu GC-2030",
      "manufacturer": "Shimadzu",
      "status": "available",
      "description": "用于残留溶剂检测、挥发性成分分析",
      "location": "QC实验室-B区",
      "calibration_interval_days": 365,
      "last_calibration_date": "2025-05-08",
      "next_calibration_date": "2026-05-07",
      "is_available": true,
      "calibration_status": "soon",
      "created_at": "2026-05-02T10:00:00Z",
      "updated_at": "2026-05-02T10:00:00Z"
    }
  ]
}
```

### 获取仪器详情
```bash
curl -X GET http://localhost:8000/api/instruments/<instrument_id>/ \
  -H "Authorization: Bearer <your_access_token>"
```

---

## 3. 预约管理

### 创建预约
```bash
curl -X POST http://localhost:8000/api/reservations/ \
  -H "Authorization: Bearer <your_access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "instrument": "550e8400-e29b-41d4-a716-446655440000",
    "start_time": "2026-05-03T10:00:00",
    "end_time": "2026-05-03T12:00:00",
    "purpose": "HPLC 含量测定 - 批次 #20260501"
  }'
```

**成功响应 (201 Created):**
```json
{
  "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "user": {...},
  "instrument": {...},
  "start_time": "2026-05-03T10:00:00Z",
  "end_time": "2026-05-03T12:00:00Z",
  "status": "confirmed",
  "purpose": "HPLC 含量测定 - 批次 #20260501",
  "created_at": "2026-05-02T10:30:00Z",
  "updated_at": "2026-05-02T10:30:00Z"
}
```

**时间段冲突响应 (400 Bad Request):**
```json
{
  "detail": "该时间段已被预约，请选择其他时间"
}
```

### 获取预约列表
```bash
curl -X GET http://localhost:8000/api/reservations/ \
  -H "Authorization: Bearer <your_access_token>"
```

### 取消预约
```bash
curl -X POST http://localhost:8000/api/reservations/<reservation_id>/cancel/ \
  -H "Authorization: Bearer <your_access_token>"
```

---

## 4. 使用管理

### 开始使用
```bash
curl -X POST http://localhost:8000/api/reservations/<reservation_id>/start_usage/ \
  -H "Authorization: Bearer <your_access_token>"
```

**响应示例:**
```json
{
  "reservation": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "in_progress",
    ...
  },
  "usage_record": {
    "id": "uuid-here",
    "start_time": "2026-05-03T10:05:00Z",
    "end_time": null,
    "duration_minutes": null,
    ...
  }
}
```

### 结束使用
```bash
curl -X POST http://localhost:8000/api/reservations/<reservation_id>/end_usage/ \
  -H "Authorization: Bearer <your_access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "notes": "样品分析完成，检测结果符合质量标准，共完成12个样品检测"
  }'
```

**响应示例:**
```json
{
  "reservation": {
    "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "status": "completed",
    ...
  },
  "usage_record": {
    "id": "uuid-here",
    "start_time": "2026-05-03T10:05:00Z",
    "end_time": "2026-05-03T11:45:00Z",
    "duration_minutes": 100,
    "notes": "样品分析完成，检测结果符合质量标准，共完成12个样品检测",
    ...
  }
}
```

### 获取使用记录
```bash
curl -X GET http://localhost:8000/api/usage-records/ \
  -H "Authorization: Bearer <your_access_token>"
```

---

## 5. 校准管理

### 获取校准计划列表
```bash
curl -X GET http://localhost:8000/api/calibration-plans/ \
  -H "Authorization: Bearer <your_access_token>"
```

### 手动检查校准到期 (管理员)
```bash
curl -X POST http://localhost:8000/api/calibration-plans/check_calibration_due/ \
  -H "Authorization: Bearer <admin_access_token>"
```

**响应示例:**
```json
{
  "message": "检查完成，发现 1 台仪器校准已到期"
}
```

### 执行校准 (管理员)
```bash
curl -X POST http://localhost:8000/api/calibration-plans/<plan_id>/perform_calibration/ \
  -H "Authorization: Bearer <admin_access_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "notes": "校准执行完成，各项技术指标符合JJG 705-2014液相色谱仪检定规程要求。",
    "certificate_number": "CAL-2026-QC-001"
  }'
```

**响应示例:**
```json
{
  "id": "uuid-here",
  "instrument": {...},
  "scheduled_date": "2026-05-07",
  "performed_date": "2026-05-02",
  "performed_by": {...},
  "status": "completed",
  "notes": "校准执行完成，各项技术指标符合JJG 705-2014液相色谱仪检定规程要求。",
  "certificate_number": "CAL-2026-QC-001",
  "next_scheduled_date": "2027-05-02",
  "created_at": "2026-05-02T10:00:00Z",
  "updated_at": "2026-05-02T12:00:00Z"
}
```

---

## 6. 审计日志 (管理员)

### 获取审计日志列表
```bash
curl -X GET http://localhost:8000/api/audit-logs/ \
  -H "Authorization: Bearer <admin_access_token>"
```

**响应示例:**
```json
{
  "count": 10,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "uuid-here",
      "user": {...},
      "instrument": "uuid-here",
      "reservation": "uuid-here",
      "action": "reservation_create",
      "action_display": "创建预约",
      "description": "用户 lab_user 为仪器 高效液相色谱仪 (HPLC) 创建了预约",
      "ip_address": "172.18.0.1",
      "created_at": "2026-05-02T10:30:00Z"
    }
  ]
}
```

---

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

---

## 完整测试流程脚本

保存为 `test_flow.sh` 并运行：

```bash
#!/bin/bash

BASE_URL="http://localhost:8000"

echo "=== 1. 登录实验员 ==="
LAB_TOKEN=$(curl -s -X POST "$BASE_URL/api/auth/login/" \
  -H "Content-Type: application/json" \
  -d '{"username":"lab_user","password":"lab123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access'])")

echo "Lab User Token: $LAB_TOKEN"

echo ""
echo "=== 2. 获取仪器列表 ==="
curl -s -X GET "$BASE_URL/api/instruments/" \
  -H "Authorization: Bearer $LAB_TOKEN" | python3 -m json.tool

echo ""
echo "=== 3. 登录管理员获取仪器 ID ==="
ADMIN_TOKEN=$(curl -s -X POST "$BASE_URL/api/auth/login/" \
  -H "Content-Type: application/json" \
  -d '{"username":"instrument_admin","password":"admin123"}' | python3 -c "import sys,json; print(json.load(sys.stdin)['access'])")

# 获取第一个仪器ID
INSTRUMENT_ID=$(curl -s -X GET "$BASE_URL/api/instruments/" \
  -H "Authorization: Bearer $LAB_TOKEN" | python3 -c "import sys,json; print(json.load(sys.stdin)['results'][0]['id'])")

echo "Instrument ID: $INSTRUMENT_ID"

echo ""
echo "=== 4. 创建预约 (明天 10:00-12:00) ==="
TOMORROW=$(date -v+1d +"%Y-%m-%d")
curl -s -X POST "$BASE_URL/api/reservations/" \
  -H "Authorization: Bearer $LAB_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{
    \"instrument\": \"$INSTRUMENT_ID\",
    \"start_time\": \"${TOMORROW}T10:00:00\",
    \"end_time\": \"${TOMORROW}T12:00:00\",
    \"purpose\": \"API 测试预约\"
  }" | python3 -m json.tool

echo ""
echo "=== 5. 尝试同时间段重复预约 (应该失败) ==="
curl -s -X POST "$BASE_URL/api/reservations/" \
  -H "Authorization: Bearer $LAB_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{
    \"instrument\": \"$INSTRUMENT_ID\",
    \"start_time\": \"${TOMORROW}T10:00:00\",
    \"end_time\": \"${TOMORROW}T12:00:00\",
    \"purpose\": \"重复预约测试\"
  }" | python3 -m json.tool

echo ""
echo "=== 6. 检查校准到期 (管理员) ==="
curl -s -X POST "$BASE_URL/api/calibration-plans/check_calibration_due/" \
  -H "Authorization: Bearer $ADMIN_TOKEN" | python3 -m json.tool

echo ""
echo "=== 7. 查看审计日志 (管理员) ==="
curl -s -X GET "$BASE_URL/api/audit-logs/" \
  -H "Authorization: Bearer $ADMIN_TOKEN" | python3 -m json.tool

echo ""
echo "=== 测试完成 ==="
```
