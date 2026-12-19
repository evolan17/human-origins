import { spawnSync } from "node:child_process";
const args = [
  "compose",
  "-p",
  "origins-qa",
  "-f",
  "compose.yaml",
  "-f",
  "infra/acceptance.yaml",
];
function run(command, args, env = process.env) {
  const result = spawnSync(command, args, { stdio: "inherit", env });
  if (result.status !== 0) throw new Error("Command failed: " + command);
}
run("docker", [...args, "up", "--build", "-d", "--wait"]);
try {
  run(process.execPath, ["node_modules/@playwright/test/cli.js", "test"], {
    ...process.env,
    E2E_ORIGIN: "http://localhost:18080",
    E2E_PROVIDER: "test",
  });
} finally {
  run("docker", [...args, "down"]);
}
