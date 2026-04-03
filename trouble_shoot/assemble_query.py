from trouble_shoot.models import LayerData
import pandas as pd


def assemble_search_result(task, changesets):
    """
    :task: 任务
    :joinedDataList: 查询的queryset
    """
    fetch_layer_status = task.fetch_layer_status
    layerDataList_ = []
    if fetch_layer_status == "8":
        layerDataList = LayerData.objects.filter(task=task)
        if layerDataList:
            for layerData in layerDataList:
                layerData = layerData.layerData
                layerDataList_.append(layerData)
        else:
            layerDataList_.append(
                {
                    "file_key": task.fileKey,
                    "layerId": task.layerId,
                    "info": "没有查找到该layer的相关信息"

                }
            )
    else:
        layerDataList_.append(
            {
                "file_key": task.fileKey,
                "layerId": task.layerId,
                "msg": task.get_fetch_layer_status_display()
            }
        )

    assemble_result = {"changesets": [], "layerData": layerDataList_,
                       "message_status": task.get_message_status_display()}

    for changeset in changesets:
        change_set = changeset.change_set
        documentId = change_set["documentId"] if "documentId" in change_set else ""
        fileKey = change_set["fileKey"] if "fileKey" in change_set else ""
        userId = change_set["userId"] if "userId" in change_set else ""
        actionSerialId = change_set["actionSerialId"] if "actionSerialId" in change_set else ""
        createAt = change_set["createAt"] if "createAt" in change_set else ""

        assemble_result["changesets"].append(
            {
                "id": changeset.id,
                "idx": change_set["idx"] if "idx" in change_set else "",
                "userId": userId,
                "fileKey": fileKey,
                "documentId": documentId,
                "actionSerialId": actionSerialId,
                "createAt": createAt,
            }
        )

    return assemble_result


def get_session_update_time(sessionDataList):
    df = pd.json_normalize(sessionDataList, errors='ignore')
    df['updateTime'] = df.groupby("session_data._source.sessionId")['session_data._source.createTime'].transform('max')
    res = df.to_dict(orient='records')
    assemble_data_list = []
    for log in res:
        assemble_data = {}
        for k, v in log.items():
            if k in ["session_data._source.createTime",
                     "session_data._source.browserName",
                     "session_data._source.browserVersion",
                     "session_data._source.masterVersion",
                     "session_data._source.os",
                     "session_data._source.osVersion",
                     "session_data._source.documentId",
                     "session_data._source.fileKey",
                     "session_data._source.gpuApi",
                     "session_data._source.gpuVendor",
                     "session_data._source.noAccessPermission",
                     "session_data._source.sessionId",
                     "session_data._source.userId",
                     "session_data._source.userName",
                     "session_data._source.createTime",
                     "updateTime"]:
                assemble_data[k] = v
        assemble_data_list.append(assemble_data)
    return assemble_data_list
