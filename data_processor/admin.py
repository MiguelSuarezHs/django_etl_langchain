from django.contrib import admin
from .models import Registro

@admin.register(Registro)
class RegistroAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'documento', 'correo_electronico', 'telefono_1', 'mejor_canal', 'contactar_al')
    
    