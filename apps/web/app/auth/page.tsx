"use client";
import { useState, FormEvent } from "react";
import { api } from "@origins/api";
import { useEnglish } from "../language";
import { Button } from "../ui/button";
export default function Auth() {
  const en = useEnglish();
  const [register, set] = useState(false),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    wait(true);
    try {
      await api(
        "/auth/" + (register ? "register" : "login"),
        "POST",
        Object.fromEntries(new FormData(e.currentTarget)),
      );
      const url = new URL(
        new URLSearchParams(location.search).get("next") || "/",
        location.origin,
      );
      location.assign(
        url.origin === location.origin && url.pathname !== "/auth"
          ? url.href
          : "/me",
      );
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  return (
    <main className="auth">
      <form className="sheet" onSubmit={submit}>
        <div className="kicker">人间来处</div>
        <h1>
          {en
            ? register
              ? "Create an account"
              : "Welcome back"
            : register
              ? "创建账号"
              : "欢迎回来"}
        </h1>
        <label>
          {en ? "Email" : "邮箱"}
          <input required type="email" name="email" autoComplete="email" />
        </label>
        <label>
          {en ? "Password" : "密码"}
          <input
            required
            minLength={10}
            maxLength={128}
            type="password"
            name="password"
            placeholder="10 至 128 位"
            autoComplete={register ? "new-password" : "current-password"}
          />
        </label>
        <p role="alert">{error}</p>
        <Button className="w-full" disabled={busy}>
          {en
            ? register
              ? "Register and sign in"
              : "Sign in"
            : register
              ? "注册并登录"
              : "登录"}
        </Button>
        <button
          className="swap"
          type="button"
          onClick={() => {
            set(!register);
            fail("");
          }}
        >
          {en
            ? register
              ? "Already registered? Sign in"
              : "Create an account"
            : register
              ? "已有账号，去登录"
              : "还没有账号？注册"}
        </button>
      </form>
    </main>
  );
}
