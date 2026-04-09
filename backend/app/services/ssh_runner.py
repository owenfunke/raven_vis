import base64
import json
import shlex
import time
from dataclasses import dataclass

import paramiko

from app.config import Settings


class SshExecutionError(Exception):
    pass


@dataclass
class SshExecutionResult:
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: int


class RavenSshRunner:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _build_client(self) -> paramiko.SSHClient:
        client = paramiko.SSHClient()

        if self.settings.raven_strict_host_key_checking:
            if self.settings.raven_ssh_known_hosts_path:
                client.load_host_keys(self.settings.raven_ssh_known_hosts_path)
            else:
                client.load_system_host_keys()
            client.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        return client

    def run(self, molecule: str, max_steps: int, prompt: str) -> SshExecutionResult:
        prompt_b64 = base64.b64encode(prompt.encode("utf-8")).decode("ascii")
        prompt_json = json.dumps({"prompt": prompt})
        remote_command = self.settings.raven_remote_command_template.format(
            molecule=molecule,
            max_steps=max_steps,
            prompt=prompt,
            prompt_b64=prompt_b64,
            prompt_json=prompt_json,
            prompt_json_shlex=shlex.quote(prompt_json),
        )
        command = f"cd {self.settings.raven_remote_workdir} && {remote_command}"

        attempts = max(1, self.settings.raven_max_retries + 1)
        backoff_seconds = max(0, self.settings.raven_retry_backoff_ms) / 1000

        last_result: SshExecutionResult | None = None
        for attempt in range(attempts):
            started = time.time()
            try:
                client = self._build_client()
                connect_kwargs = {
                    "hostname": self.settings.raven_ssh_host,
                    "port": self.settings.raven_ssh_port,
                    "username": self.settings.raven_ssh_user,
                    "timeout": self.settings.raven_timeout_seconds,
                    "auth_timeout": self.settings.raven_timeout_seconds,
                    "banner_timeout": self.settings.raven_timeout_seconds,
                    "look_for_keys": False,
                    "allow_agent": False,
                }

                if self.settings.raven_ssh_private_key_path:
                    connect_kwargs["key_filename"] = self.settings.raven_ssh_private_key_path
                else:
                    connect_kwargs["password"] = self.settings.raven_ssh_password

                client.connect(**connect_kwargs)
                stdin, stdout, stderr = client.exec_command(
                    command,
                    timeout=self.settings.raven_timeout_seconds,
                )
                stdin.close()
                out = stdout.read().decode("utf-8", errors="replace")
                err = stderr.read().decode("utf-8", errors="replace")
                exit_code = stdout.channel.recv_exit_status()
                client.close()

                duration_ms = int((time.time() - started) * 1000)
                last_result = SshExecutionResult(
                    stdout=out,
                    stderr=err,
                    exit_code=exit_code,
                    duration_ms=duration_ms,
                )

                if exit_code == 0:
                    return last_result
            except Exception as exc:
                duration_ms = int((time.time() - started) * 1000)
                last_result = SshExecutionResult(
                    stdout="",
                    stderr=str(exc),
                    exit_code=1,
                    duration_ms=duration_ms,
                )

            if attempt < attempts - 1:
                time.sleep(backoff_seconds)

        if last_result is None:
            raise SshExecutionError("SSH execution did not run")

        raise SshExecutionError(
            f"SSH command failed with exit code {last_result.exit_code}: {last_result.stderr.strip()}"
        )
