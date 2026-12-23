# utils/admin_ui.py
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse, Response

router = APIRouter()

# --------------------
# Admin Login Page
# --------------------
@router.get("/admin-login")
def admin_login_page():
    return HTMLResponse("""
<!DOCTYPE html>
<html>
<head>
    <title>Admin Login</title>
    <style>
        body {
            font-family: Arial;
            background: #f0f2f5;
            height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
        }
        .box {
            background: white;
            padding: 32px;
            width: 350px;
            border-radius: 10px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        }
        h2 { text-align: center; }
        input, button {
            width: 100%;
            margin-top: 12px;
            padding: 10px;
        }
        button {
            background: #2563eb;
            color: white;
            border: none;
            cursor: pointer;
            border-radius: 6px;
        }
        .error { color: red; text-align: center; margin-top: 10px; }
    </style>
</head>
<body>
<div class="box">
    <h2>Admin Login</h2>
    <input id="email" type="email" placeholder="Email" />
    <input id="password" type="password" placeholder="Password" />
    <button onclick="login()">Login</button>
    <div id="error" class="error"></div>
</div>

<script>
async function login() {
    const form = new URLSearchParams();
    form.append("username", document.getElementById("email").value);
    form.append("password", document.getElementById("password").value);

    const res = await fetch("/auth/token", { method: "POST", body: form });

    if (!res.ok) {
        document.getElementById("error").textContent = "Invalid credentials";
        return;
    }

    const data = await res.json();
    document.cookie = "admin_access_token=" + data.access_token + "; path=/; SameSite=Strict; Secure";
    window.location.href = "/admin";
}
</script>
</body>
</html>
""")

# --------------------
# Logout
# --------------------
@router.get("/admin-logout")
def admin_logout():
    response = RedirectResponse("/admin-login")
    response.delete_cookie("admin_access_token", path="/")
    return response

# --------------------
# Inject Logout Button into sqladmin UI
# --------------------
@router.get("/admin/logout.js")
def admin_logout_js():
    return Response(
        """
(function () {
    function injectLogout() {
        const header = document.querySelector("header");
        if (!header || document.getElementById("admin-logout-btn")) return;

        const btn = document.createElement("a");
        btn.id = "admin-logout-btn";
        btn.href = "/admin-logout";
        btn.innerText = "Logout";
        btn.style.marginLeft = "16px";
        btn.style.color = "#ef4444";
        btn.style.fontWeight = "bold";
        btn.style.textDecoration = "none";

        header.appendChild(btn);
    }

    setInterval(injectLogout, 500);
})();
        """,
        media_type="application/javascript"
    )
