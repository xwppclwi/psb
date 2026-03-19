# TOOLS.md - Backend Agent 工具配置

## 模型配置

[default]
model = "claude-sonnet-4-20250514"
# 后端开发需要代码生成和逻辑能力

## 技术栈详情

### .NET Core
version = "8.0"
sdk = "dotnet-sdk-8.0"

### 关键 NuGet 包
[packages]
web = "Microsoft.AspNetCore.App"
efcore = "Microsoft.EntityFrameworkCore 8.0"
mysql = "Pomelo.EntityFrameworkCore.MySql 8.0"
jwt = "Microsoft.AspNetCore.Authentication.JwtBearer 8.0"
swagger = "Swashbuckle.AspNetCore 6.5"
validation = "FluentValidation 11.0"
mapper = "AutoMapper 12.0"

## 技能工具

### 代码生成
- **dotnet-cli**: 创建项目、添加包、生成代码
- **ef-cli**: 数据库迁移

### 数据库
- **mysql**: 连接、查询、管理
- **ef-core**: migrations, scaffolding

### 测试
- **xunit**: 单元测试框架
- **moq**: 模拟框架

## 常用命令

```bash
# 创建项目
dotnet new webapi -n MyProject
dotnet add package Pomelo.EntityFrameworkCore.MySql

# 数据库
dotnet ef migrations add InitialCreate
dotnet ef database update

# 运行
dotnet run

# 测试
dotnet test
```

## 项目结构模板

```
backend/
├── Controllers/        # API 控制器
├── Models/            # 实体类
├── DTOs/              # 数据传输对象
├── Services/          # 业务逻辑
├── Repositories/      # 数据访问
├── Data/              # DbContext
├── Middleware/        # 中间件
├── Configurations/    # 配置类
└── Tests/             # 单元测试
```
