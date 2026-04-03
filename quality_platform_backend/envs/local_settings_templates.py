# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True
ALLOWED_HOSTS = ['*']

#Database
"""必填项"""
# https://docs.djangoproject.com/en/4.1/ref/settings/#databases
# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.mysql',
#         'NAME': '****',
#         'USER': '****',
#         'PASSWORD': '****',
#         'HOST': '****',
#         'PORT': '****',
#     }
# }

# celery
"""必填项"""
# CELERY_BROKER_URL = 'redis://:Password123@redis@127.0.0.1:6379/*'

TIME_ZONE = 'Asia/Shanghai'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60

# django_celery_results
CELERY_RESULT_BACKEND = 'django-db'
CELERY_CACHE_BACKEND = 'django-cache'

# celery_beat
DJANGO_CELERY_BEAT_TZ_AWARE = False
