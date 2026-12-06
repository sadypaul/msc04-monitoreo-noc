from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)

        if user is not None and user.is_active:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, 'Credenciales inválidas o usuario inactivo.')

    return render(request, 'core_auth/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


def error_403_view(request, exception=None):
    return render(request, '403.html', status=403)