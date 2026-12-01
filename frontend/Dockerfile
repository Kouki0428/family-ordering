# 前端 Dockerfile - 构建 + Nginx 部署
# 使用国内可用的镜像

# 构建阶段
FROM registry.cn-hangzhou.aliyuncs.com/library/node:20-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm install -i https://registry.npmmirror.com
COPY . .
RUN npm run build

# 生产环境：Nginx 部署
FROM registry.cn-hangzhou.aliyuncs.com/library/nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
