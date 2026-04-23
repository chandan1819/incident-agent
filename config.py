from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    anthropic_api_key: str = ""
    slack_webhook_url: str = ""
    k8s_in_cluster: bool = False
    k8s_kubeconfig_path: str = "~/.kube/config"
    prometheus_url: str = "http://localhost:9090"
    mock_mode: bool = True
    auto_remediate: bool = False
    confidence_threshold: int = 85
    max_agent_iterations: int = 10
    log_dir: str = "logs"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


config = Config()
