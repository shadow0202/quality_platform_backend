from django.contrib import admin

# Register your models here.
from eval_import.models import FileType, CaseUse, Caseset, File, Operation, Product, PerformanceTask, PerformanceData, \
    ValidateData, EvalTask, EvalLayers, EvalMgUrl, EvalMgLayer, EvalData

admin.site.register(FileType)
admin.site.register(CaseUse)


class CasesetAdmin(admin.ModelAdmin):
    fields = ('caseset', 'file_type', 'case_use', 'count')


admin.site.register(Caseset, CasesetAdmin)

admin.site.register(File)
admin.site.register(Operation)
admin.site.register(Product)
admin.site.register(PerformanceTask)
admin.site.register(PerformanceData)
admin.site.register(ValidateData)
admin.site.register(EvalTask)
admin.site.register(EvalLayers)
admin.site.register(EvalMgUrl)
admin.site.register(EvalMgLayer)
admin.site.register(EvalData)
