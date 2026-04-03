import json
from urllib.parse import urljoin

import requests

from common.mysqldb_helper import MysqldbHelper


class FeishuApiTools:
    def __init__(self):
        self.base_url = "https://open.feishu.cn/open-apis/"
        self.headers = {"Content-Type": "application/json"}
        self.app_id = "cli_a163bb8b8e38900e"
        self.app_secret = "8cZ56vcNOskdnXVrnxPUpdvfMlCbek56"

        # 获取企业飞书token
        token_url_path = "auth/v3/tenant_access_token/internal"
        data = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        request = requests.post(url=urljoin(self.base_url, token_url_path), headers=self.headers, json=data)
        self.tenant_access_token = json.loads(request.content)['tenant_access_token']

    def get_user_id(self, mobiles):
        """ 根据注册手机号获取用户user_id
        :param tenant_access_token: token
        :return: user_id
        """
        userurl = "https://open.feishu.cn/open-apis/user/v1/batch_get_id?mobiles=%s" % mobiles
        headers = {"Authorization": "Bearer %s" % self.tenant_access_token}
        request = requests.get(url=userurl, headers=headers)
        response = json.loads(request.content)['data']['mobile_users'][mobiles][0]['user_id']
        return response

    def get_open_id(self):
        """ 根据注册手机号获取用户open_id

        :param tenant_access_token: token
        :return: open_id
        """
        mobiles = "17798068615"  # todo
        userurl = "https://open.feishu.cn/open-apis/user/v1/batch_get_id?mobiles=%s" % mobiles
        headers = {"Authorization": "Bearer %s" % self.tenant_access_token}
        request = requests.get(url=userurl, headers=headers)
        response = json.loads(request.content)['data']['mobile_users'][mobiles][0]['open_id']
        return response

    def get_group_chat_id(self):
        """ 获取所有加入企业机器人群id

        :param tenant_access_token: token
        :return: chat_ids
        """
        chaturl = "https://open.feishu.cn/open-apis/chat/v4/list?page_size=20"
        headers = {"Authorization": "Bearer %s" % self.tenant_access_token, "Content-Type": "application/json"}
        request = requests.get(url=chaturl, headers=headers)
        response = json.loads(request.content)['data']['groups']
        return response

    def chat_send_msg(self, user_open_id, chat_id):
        """ 向飞书群中指定人发送消息

        :param user_open_id:        user_id 或者 open_id
        :param chat_id:             群id
        :param tenant_access_token: token
        :return:
        """
        sendurl = "https://open.feishu.cn/open-apis/message/v4/send/"
        headers = {"Authorization": "Bearer %s" % self.tenant_access_token, "Content-Type": "application/json"}
        data = {"chat_id": chat_id,
                "msg_type": "text",
                "content": {
                    "text": "%s<at user_id=\"%s\">test</at>" % ("messages", user_open_id)
                }
                }

        request = requests.post(url=sendurl, headers=headers, json=data)
        print(request.content)

    def user_send_msg(self, user_open_id):
        """ 向飞书指定人发送消息

        :param user_open_id:        user_id 或者 open_id
        :param tenant_access_token: token
        :return:
        """
        sendurl = "https://open.feishu.cn/open-apis/message/v4/send/"
        headers = {"Authorization": "Bearer %s" % self.tenant_access_token, "Content-Type": "application/json"}

        data = {"user_id": user_open_id,
                "msg_type": "text",
                "content": {
                    "text": "%s<at user_id=\"%s\">test</at>" % ("messages", user_open_id)
                }
                }
        request = requests.post(url=sendurl, headers=headers, json=data)
        print(request.content)

    def get_members(self, chat_id, page_token):
        """ 根据群id查询群中所有用户信息(可以获取指定人的open_id)
        :param chat_id:             群id
        :param tenant_access_token: token
        :return: {
            "member_id": "ou_a0e94d9e261086cccb33ad10b410bcb7",
            "member_id_type": "open_id",
            "name": "王炳琦",
            "tenant_key": "2e085c7cfa0f5654"
            }
        """
        url_path = f"im/v1/chats/{chat_id}/members"
        url = urljoin(self.base_url, url_path)
        headers = {"Authorization": "Bearer %s" % self.tenant_access_token, "Content-Type": "application/json"}
        params = {}
        if page_token != "":
            params = {
                "page_token": page_token
            }

        request = requests.get(url=url, headers=headers, params=params)
        return json.loads(request.content)


# MasterGo Oncall chat_id:oc_99459a4877b80b581241ad7e98ac46c1
user_list = []
id = 1
f = FeishuApiTools()
res = f.get_members("oc_99459a4877b80b581241ad7e98ac46c1", "")
for user in res["data"]["items"]:
    user_list.append(
        [
            id, user["member_id"], user["member_id_type"], user["name"], user["tenant_key"]
        ]
    )
    id += 1

while True:
    if res["data"]["has_more"]:
        page_token = res["data"]["page_token"]
        res = f.get_members("oc_99459a4877b80b581241ad7e98ac46c1", page_token)
        for user in res["data"]["items"]:
            user_list.append(
                [
                    id, user["member_id"], user["member_id_type"], user["name"], user["tenant_key"]
                ]
            )
            id += 1
    else:
        break

# mysqlHeler = MysqldbHelper("eval_platform_dev")
# table = 'utilities_feishumembers'
# key = ["id", "member_id", "member_id_type", "name", "tenant_key"]
# value = user_list
# print(value)
# mysqlHeler.insertMany(table, key, value)
