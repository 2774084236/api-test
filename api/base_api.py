# -*- coding: utf-8 -*-
"""接口类基类：所有业务接口类继承它，统一拿到 client"""
from common.http_client import HttpClient


class BaseApi:
    def __init__(self, client: HttpClient):
        self.client = client
