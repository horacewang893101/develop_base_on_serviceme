````skill
---
name: custom-css
description: >
  ServiceMe 平台产品样式自定义技能。当交付同学需要修改产品 UI 样式时触发，
  包括：改 logo 位置、修改字体/颜色/背景、隐藏菜单按钮、自定义主题色等。
  触发词：「改样式」「自定义 CSS」「修改 logo」「隐藏菜单」「换主题色」等。
---

# 产品样式自定义

ServiceMe 支持通过挂载 CSS 文件的方式修改产品样式，完全不需要修改产品源代码。

## 完整流程

```
① 开发 CSS 文件（本地）
② 将 CSS 文件挂载到前端 nginx 静态资源目录
③ 在产品环境变量中配置 CUSTOM_CSS 指向 CSS 文件路径
```

运行以下命令快速初始化一个 CSS 定制项目：

```bash
make new-css PROJECT_NAME=my-custom-css
```

这会在 `projects/my-custom-css/` 目录下生成模板文件并打印下一步操作。

---

## 第一步：选择 CSS 元素

ServiceMe 前端提供两种稳定的选择器方式，**必须用这两种，不要用随机 className**。

### 方式 A：`data-sm-id` 属性（推荐）

打开浏览器 DevTools（F12），在 Elements 面板中搜索 `data-sm-id`，找到目标节点最近的 `data-sm-id` 属性值。

```css
/* 示例：隐藏顶部的 NEXT 标签 */
[data-sm-id="logo-tag"] {
  display: none;
}

/* 示例：修改侧边栏背景色 */
[data-sm-id="sidebar"] {
  background-color: #1a1a2e;
}
```

### 方式 B：className 前缀匹配

```css
/* 用前缀匹配，不要包含尾部随机字符串 */
[class^="_next-home-desk_"] {
  background-color: yellow;
}
```

⚠️ **注意**：className 尾部有随机字符（如 `_next-home-desk_kk3rb_1`），产品每次发版都会变，会导致样式失效。**必须用前缀匹配，不要复制完整 className**。

找不到 `data-sm-id`？联系产品团队，评估后会补充。

---

## 第二步：挂载 CSS 文件

### 把 CSS 文件放到 nginx 静态资源目录

在 `docker-compose.yml` 或 `docker run` 命令中，把本地的 `custom.css` 挂载到 `/usr/share/nginx/static/` 目录下：

```yaml
# docker-compose.yml 示例
services:
  serviceme-frontend:
    image: servicemerelease.azurecr.io/serviceme-frontend:${SERVICEME_VERSION}
    volumes:
      - ./custom.conf:/etc/nginx/custom_conf/custom.conf   # nginx 路径配置
      - ./static:/usr/share/nginx/static                    # 静态资源目录
    ports:
      - "80:80"
```

`custom.conf` 的内容（告诉 nginx 如何暴露静态目录下的文件）：

```nginx
location /custom-assets/ {
  root /usr/share/nginx/static/;
}
```

这样，`./static/custom.css` 就会被发布到 `https://客户域名/custom-assets/custom.css`。

---

## 第三步：配置 CUSTOM_CSS 环境变量

进入产品后台：`https://客户域名/settings/system/environment`

新建环境变量：

| 键 | 值 |
|----|----|
| `CUSTOM_CSS` | `["./custom-assets/custom.css"]` |

保存后刷新页面，样式生效。

---

## 常见场景速查

| 需求 | CSS 写法 |
|------|----------|
| 隐藏顶部某个按钮 | `[data-sm-id="xxx"] { display: none; }` |
| 修改主色调 | `[data-sm-id="xxx"] { color: #yourcolor; }` |
| 更换背景 | `[data-sm-id="main-layout"] { background: url(...); }` |
| 修改字体 | `body { font-family: 'Your Font', sans-serif; }` |
| 替换 Logo 图片 | `[data-sm-id="logo-img"] { content: url('./your-logo.svg'); }` |

---

## 多个 CSS 文件

`CUSTOM_CSS` 支持同时加载多个文件（按顺序加载，后面的优先级更高）：

```json
["./custom-assets/base.css", "./custom-assets/theme.css"]
```

---

## AI 辅助工作流

当交付同学描述需求时，AI 助手应该：

1. **确认目标元素**：引导用户打开 DevTools，找到对应的 `data-sm-id` 或 className 前缀
2. **生成 CSS 代码**：根据需求直接生成对应 CSS，放到项目的 `static/custom.css` 中
3. **检查 nginx 配置**：确认 `custom.conf` 正确暴露了静态资源路径
4. **提醒配置环境变量**：告知用户去产品后台配置 `CUSTOM_CSS`

---

## 参考文档

- Wiki 详细指南（随时可在线查看最新版）：
  ```bash
  make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 236'
  ```
- nginx 挂载静态资源指南：
  ```bash
  make wiki ARGS='--wiki-id SERVICEME-NEXT.wiki --page-id 237'
  ```
````
