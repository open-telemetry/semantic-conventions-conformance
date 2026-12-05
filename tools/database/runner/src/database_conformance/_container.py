# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

"""Shared Testcontainers lifecycle for database backends."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from importlib import resources
from time import monotonic, sleep
from types import TracebackType
from typing import TypeVar, cast

from docker.errors import DockerException
from testcontainers.core.container import DockerContainer, ExecConfig
from testcontainers.core.wait_strategies import (
    WaitStrategy,
    WaitStrategyTarget,
)

from opentelemetry.conformance._env import timeout_seconds

DATABASE_HOST = "127.0.0.1"
_STARTUP_TIMEOUT = ("OTEL_CONFORMANCE_DATABASE_STARTUP_TIMEOUT", 60.0)
_POLL_INTERVAL_SECONDS = 0.25

_PortBinding = int | tuple[str, int] | None
_DatabaseContainerT = TypeVar("_DatabaseContainerT", bound="DatabaseContainer")


class DatabaseBackendError(RuntimeError):
    """A managed database could not be started or initialized."""


class _DatabaseReadyWaitStrategy(WaitStrategy):
    def __init__(self, command: list[str]) -> None:
        super().__init__()
        self._command = command

    def wait_until_ready(self, container: WaitStrategyTarget) -> None:
        if not isinstance(container, DockerContainer):
            raise TypeError("Database readiness requires a DockerContainer")

        wrapped = container.get_wrapped_container()
        deadline = monotonic() + self._startup_timeout
        last_exit_code: int | None = None
        last_output = ""
        while True:
            wrapped.reload()
            state: Mapping[str, object] = wrapped.attrs["State"]
            if state["Status"] in ("exited", "dead"):
                raise RuntimeError(
                    "Container exited during startup "
                    f"(Docker exit code: {state['ExitCode']}, "
                    f"OOMKilled: {state['OOMKilled']})"
                )
            if monotonic() > deadline:
                raise TimeoutError(
                    f"Command execution did not succeed within "
                    f"{self._startup_timeout:.3f} seconds. "
                    f"Command: {' '.join(self._command)}. "
                    f"Last readiness exit code: {last_exit_code}. "
                    f"Last output: {last_output}"
                )

            try:
                result = container.exec(self._command)
            except DockerException as error:
                last_output = str(error)
            else:
                if result.exit_code == 0:
                    return
                last_exit_code = result.exit_code
                last_output = result.output.decode("utf-8", errors="replace")
            sleep(self._poll_interval)


@dataclass(frozen=True)
class BackendSpec:
    """Everything the shared container lifecycle needs for one database."""

    name: str
    image: str
    port: int
    database: str
    user: str
    password: str
    environment: tuple[tuple[str, str], ...]
    ready_command: tuple[str, ...]
    schema_copy: tuple[str, str] | None
    initialize_command: tuple[str, ...] | None
    initialize_environment: tuple[tuple[str, str], ...] = ()
    variables: tuple[tuple[str, str], ...] = ()
    hostname: str | None = None
    fixed_ports: tuple[int, ...] = ()
    startup_timeout_seconds: float = _STARTUP_TIMEOUT[1]


class DatabaseContainer:
    """Own one disposable database and run its optional initialization."""

    def __init__(
        self,
        spec: BackendSpec,
        *,
        container_factory: Callable[[str], DockerContainer],
    ) -> None:
        self._spec = spec
        self._container_factory = container_factory
        self._container: DockerContainer | None = None
        self._published_port: int | None = None

    @property
    def variables(self) -> Mapping[str, str]:
        if self._published_port is None:
            raise DatabaseBackendError(
                f"{self._spec.name} has not been started"
            )
        variables = {
            "DATABASE_HOST": DATABASE_HOST,
            "DATABASE_PORT": str(self._published_port),
            "DATABASE_NAME": self._spec.database,
            "DATABASE_USER": self._spec.user,
            "DATABASE_PASSWORD": self._spec.password,
        }
        variables.update(self._spec.variables)
        return variables

    def start(self: _DatabaseContainerT) -> _DatabaseContainerT:
        if self._container is not None:
            raise DatabaseBackendError(
                f"{self._spec.name} has already been started"
            )

        ready = (
            _DatabaseReadyWaitStrategy(list(self._spec.ready_command))
            .with_startup_timeout(
                timedelta(
                    seconds=timeout_seconds(
                        _STARTUP_TIMEOUT[0],
                        self._spec.startup_timeout_seconds,
                    )
                )
            )
            .with_poll_interval(_POLL_INTERVAL_SECONDS)
        )
        container = self._container_factory(self._spec.image)
        for key, value in self._spec.environment:
            container.with_env(key, value)
        if self._spec.hostname is not None:
            container.with_kwargs(hostname=self._spec.hostname)
        if self._spec.schema_copy is not None:
            resource, path = self._spec.schema_copy
            schema = (
                resources.files("database_conformance")
                .joinpath(resource)
                .read_bytes()
            )
            container.with_copy_into_container(schema, path)
        container.waiting_for(ready)

        port_bindings = cast(dict[str, _PortBinding], container.ports)
        if self._spec.fixed_ports:
            for port in self._spec.fixed_ports:
                port_bindings[f"{port}/tcp"] = (DATABASE_HOST, port)
        else:
            port_bindings[f"{self._spec.port}/tcp"] = (DATABASE_HOST, 0)

        self._container = container
        try:
            container.start()
            self._published_port = container.get_exposed_port(self._spec.port)
            self._initialize_backend(container)
        except BaseException as error:
            failure = (
                self._failure_message(container, error)
                if isinstance(error, Exception)
                else str(error)
            )
            try:
                self.close()
            except DockerException as cleanup_error:
                raise DatabaseBackendError(
                    f"{failure}\n{self._spec.name} cleanup also failed: "
                    f"{cleanup_error}"
                ) from error
            if not isinstance(error, Exception) or isinstance(
                error, DatabaseBackendError
            ):
                raise
            raise DatabaseBackendError(failure) from error
        return self

    def _failure_message(
        self, container: DockerContainer, error: BaseException
    ) -> str:
        if isinstance(error, DatabaseBackendError):
            return str(error)
        logs = self._container_logs(container)
        return (
            f"Could not start {self._spec.name}: {error}\n"
            f"--- {self._spec.name} logs ---\n{logs}"
        )

    def _container_logs(self, container: DockerContainer) -> str:
        try:
            stdout, stderr = container.get_logs()
            return (
                (stdout + stderr)
                .decode(encoding="utf-8", errors="replace")
                .strip()
            )
        except Exception as log_error:
            return f"Could not read {self._spec.name} logs: {log_error}"

    def _initialize_backend(self, container: DockerContainer) -> None:
        if self._spec.initialize_command is None:
            return

        result = container.exec(
            ExecConfig(
                command=list(self._spec.initialize_command),
                environment=dict(self._spec.initialize_environment),
            )
        )
        if result.exit_code == 0:
            return

        output = result.output.decode(
            encoding="utf-8", errors="replace"
        ).strip()
        logs = self._container_logs(container)
        raise DatabaseBackendError(
            f"Could not initialize {self._spec.name}; the client exited with "
            f"{result.exit_code}\n{output}\n"
            f"--- {self._spec.name} logs ---\n{logs}"
        )

    def close(self) -> None:
        if self._container is None:
            return
        self._container.stop()
        self._container = None
        self._published_port = None

    def __enter__(self: _DatabaseContainerT) -> _DatabaseContainerT:
        return self.start()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
