-- Plan Agent 增量需求规划数据库表结构
-- 用于支持项目中途追加需求和调整

-- 项目上下文表（已有，用于存储 PRD 和规划）
CREATE TABLE IF NOT EXISTS project_context (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    agent_name TEXT NOT NULL DEFAULT 'plan-agent',
    data JSON NOT NULL,  -- 包含 PRD、规划、功能列表等
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    version INTEGER DEFAULT 1  -- PRD 版本号
);

-- 增量需求记录表
CREATE TABLE IF NOT EXISTS incremental_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    request_type TEXT NOT NULL,  -- 'append', 'modify', 'delete', 'optimize'
    input_type TEXT NOT NULL,    -- 'text', 'image', 'file', 'code', 'mixed'
    description TEXT NOT NULL,   -- 需求描述
    content_snapshot JSON,       -- 输入内容的快照（图片key、文件路径等）
    impact_analysis JSON,        -- 影响分析结果
    status TEXT DEFAULT 'pending',  -- 'pending', 'processing', 'completed', 'rejected'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- 需求变更历史表
CREATE TABLE IF NOT EXISTS requirement_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    incremental_request_id INTEGER,
    change_type TEXT NOT NULL,   -- 'add', 'modify', 'remove'
    feature_name TEXT NOT NULL,  -- 功能名称
    before_state JSON,           -- 变更前的状态
    after_state JSON,            -- 变更后的状态
    impact_modules TEXT,         -- 影响的模块（逗号分隔）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (incremental_request_id) REFERENCES incremental_requests(id)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_project_context_project_id ON project_context(project_id);
CREATE INDEX IF NOT EXISTS idx_incremental_requests_project_id ON incremental_requests(project_id);
CREATE INDEX IF NOT EXISTS idx_requirement_changes_project_id ON requirement_changes(project_id);

-- 触发器：自动更新 updated_at
CREATE TRIGGER IF NOT EXISTS update_project_context_timestamp 
AFTER UPDATE ON project_context
BEGIN
    UPDATE project_context SET updated_at = CURRENT_TIMESTAMP 
    WHERE id = NEW.id;
END;
