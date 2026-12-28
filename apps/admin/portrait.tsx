import { useState, useEffect } from "react";
import { Alert, Button, Input, Popconfirm, Select, Space, App } from "antd";
import { api, Profile, portraitArt } from "@origins/api";

export function PreviewPortrait({ p }: { p: Profile }) {
  const art = portraitArt(p, true);
  return (
    <div style={{ marginBlock: 16 }}>
      {art ? (
        <>
          <div
            role="img"
            aria-label={p.name + "肖像预览"}
            style={{
              width: 165,
              aspectRatio: "4/5",
              borderRadius: 8,
              backgroundRepeat: "no-repeat",
              ...art.style,
            }}
          />
          <small>
            {art.ai ? "AI 艺术想象" : "授权图片"}　
            {art.credit || "馆藏默认插画"}
          </small>
        </>
      ) : (
        <p>当前使用姓名字牌</p>
      )}
    </div>
  );
}
export default function PortraitEditor({
  p,
  saved,
}: {
  p: Profile;
  saved: (next: Profile) => void;
}) {
  const { message } = App.useApp();
  const [file, setFile] = useState<File>(),
    [src, preview] = useState(""),
    [credit, setCredit] = useState(""),
    [kind, select] = useState("ai"),
    [busy, wait] = useState(false);
  useEffect(() => {
    if (!file) {
      preview("");
      return;
    }
    const url = URL.createObjectURL(file);
    preview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  async function update(remove = false) {
    wait(true);
    try {
      const path =
        "/admin/persons/" + p.id + "/portrait?version_id=" + p.version_id;
      const next = remove
        ? await api<Profile>(path, "DELETE")
        : await api<Profile>(
            path +
              "&kind=" +
              kind +
              "&credit=" +
              encodeURIComponent(credit.trim()),
            "PUT",
            file,
          );
      saved(next);
      setFile(undefined);
      setCredit("");
      message.success("肖像草稿已更新，发布后公开");
    } catch (e) {
      message.error((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
      <Alert
        type="info"
        title="只上传有权使用的图片。替换或恢复默认图后，请在预览与发布中确认。"
      />
      <PreviewPortrait p={p} />
      <input
        type="file"
        aria-label="选择肖像"
        accept="image/jpeg,image/png,image/webp"
        disabled={busy}
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          if (f.size > 8 * 1024 * 1024) {
            setFile(undefined);
            message.error("图片不能超过 8 MiB");
            return;
          }
          setFile(f);
        }}
      />
      <small>
        JPEG、PNG、WebP 静态图片，最大 8 MiB，建议使用 4∶5 竖幅，人物面部居中。
      </small>
      {src && (
        <img
          alt="待上传肖像"
          src={src}
          style={{
            width: 165,
            height: 206,
            objectFit: "cover",
            objectPosition: "center 32%",
          }}
        />
      )}
      <Select
        aria-label="肖像类型"
        value={kind}
        onChange={select}
        style={{ minWidth: 180 }}
        options={[
          { value: "ai", label: "AI 艺术想象" },
          { value: "licensed", label: "授权图片" },
        ]}
      />
      <Input
        aria-label="肖像出处"
        value={credit}
        onChange={(e) => setCredit(e.target.value)}
        maxLength={180}
        placeholder="必填，公开显示的图片出处或制作说明"
      />
      <Space>
        <Button
          type="primary"
          loading={busy}
          disabled={!file || !credit.trim()}
          onClick={() => update()}
        >
          保存肖像至草稿
        </Button>
        {p.portrait && (
          <Popconfirm
            title="移除自定肖像并恢复默认显示？"
            onConfirm={() => update(true)}
          >
            <Button disabled={busy}>恢复默认肖像</Button>
          </Popconfirm>
        )}
      </Space>
    </Space>
  );
}
