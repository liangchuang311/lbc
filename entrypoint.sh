#!/bin/bash

set -e

echo "=== 初始化 PostgreSQL 数据目录 ==="
mkdir -p /var/lib/postgresql/15/main
chown -R postgres:postgres /var/lib/postgresql/15/main
chmod 700 /var/lib/postgresql/15/main

if [ ! -f /var/lib/postgresql/15/main/PG_VERSION ]; then
    su - postgres -c "/usr/lib/postgresql/15/bin/initdb -D /var/lib/postgresql/15/main --locale=en_US.UTF-8 --encoding=UTF8"
fi

echo ""
echo "=== 配置 PostgreSQL 访问权限 ==="
echo "local   all             all                                     trust" > /var/lib/postgresql/15/main/pg_hba.conf
echo "host    all             all             127.0.0.1/32            trust" >> /var/lib/postgresql/15/main/pg_hba.conf
echo "host    all             all             ::1/128                 trust" >> /var/lib/postgresql/15/main/pg_hba.conf

echo "listen_addresses = 'localhost'" >> /var/lib/postgresql/15/main/postgresql.conf
echo "port = 5432" >> /var/lib/postgresql/15/main/postgresql.conf

chown postgres:postgres /var/lib/postgresql/15/main/pg_hba.conf
chown postgres:postgres /var/lib/postgresql/15/main/postgresql.conf

echo ""
echo "=== 启动 PostgreSQL 服务 ==="
su - postgres -c "/usr/lib/postgresql/15/bin/pg_ctl -D /var/lib/postgresql/15/main start"

sleep 3

echo ""
echo "=== 创建数据库和用户 ==="
su - postgres -c "psql -c \"CREATE USER $DB_USER WITH PASSWORD '$DB_PASSWORD';\"" 2>/dev/null || true
su - postgres -c "psql -c \"CREATE DATABASE $DB_NAME OWNER $DB_USER;\"" 2>/dev/null || true
su - postgres -c "psql -c \"ALTER USER $DB_USER CREATEROLE SUPERUSER;\"" 2>/dev/null || true

echo ""
echo "=== 等待数据库准备就绪 ==="
until PGPASSWORD=$DB_PASSWORD psql -h localhost -U $DB_USER -d $DB_NAME -c "SELECT 1;" > /dev/null 2>&1; do
    echo "数据库尚未准备就绪，等待中..."
    sleep 2
done
echo "数据库已准备就绪！"

echo ""
echo "=== 执行数据库迁移 ==="
python manage.py migrate --no-input
echo "数据库迁移完成！"

echo ""
echo "=== 初始化种子数据 ==="
python manage.py seed_data
echo "种子数据初始化完成！"

echo ""
echo "=== 启动 Django 开发服务器 ==="
exec python manage.py runserver 0.0.0.0:8000
