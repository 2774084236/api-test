# -*- coding: utf-8 -*-
"""全局配置：被测系统地址、账号、以及真实系统的响应约定"""
import os

# 默认指向真实系统（Docker 里的后端，映射到宿主 8081）
# 想跑 mock 时：set BASE_URL=http://127.0.0.1:8000
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8081")

# E:\chemical\...\init.sql 里预置的管理员
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PWD = os.getenv("ADMIN_PWD", "admin123")

# 自动化专用的学生账号：没有就注册一个，已有就复用
STUDENT_USER = "stu_autotest"
STUDENT_PWD = "stu123456"

# 真实系统的响应约定（偷懒但一致：业务码 == HTTP 状态码）
SUCCESS_CODE = 200
# 未携带 token 访问受保护接口时，Spring Security 默认返回 403
UNAUTH_HTTP_STATUS = 403
