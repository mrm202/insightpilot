# For running celery worker in local 

+ In celery_app comment out from Celery configuration the following two parameters
```python
broker_use_ssl={
    "ssl_cert_reqs": ssl.CERT_NONE
},
redis_backend_use_ssl={
    "ssl_cert_reqs": ssl.CERT_NONE
},
```
