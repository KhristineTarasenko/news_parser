import requests

# Проверяем, есть ли adapters в requests
print(dir(requests))  # Посмотрим все атрибуты requests
print('adapters' in dir(requests))  # Должно быть True