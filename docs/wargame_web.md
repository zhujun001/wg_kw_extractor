# 兵棋推演 Web 界面

人类玩家可通过 Web 界面参与兵棋推演。

## 启动方式

### 1. 启动 Django 后端

```bash
cd c:\Projects\多智体\sy
python manage.py runserver 8000
```

### 2. 启动 React 前端

```bash
cd frontend
npm install
npm run dev
```

前端默认运行在 http://localhost:5173，通过 Vite 代理将 `/wargame` 请求转发到 Django。

### 3. 访问

打开 http://localhost:5173

## 功能

- **首页**：载入战场 JSON、选择对战模式（人/人、人/AI、AI/AI）、开始游戏
- **玩家界面** (`/player/:gameId?side=red|blue`)：Hex 网格、单位列表、指令面板、行动方向箭头
- **裁判界面** (`/referee/:gameId`)：全局视角、行动箭头、智能体输出

## 人类 vs 人类

两个玩家共用一台设备时，在首页创建游戏后，点击「红方玩家」「蓝方玩家」链接，分别在新标签页打开即可。
