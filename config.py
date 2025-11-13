from pydantic import BaseSettings

class Settings(BaseSettings):

    neo4j_url: str = "localhost"

    # config for the source to read germanet data from
    germanet_host: str = "127.0.0.1"
    germanet_port: str = "5432"
    germanet_db: str = "germanet18"
    germanet_user: str = "postgres"
    # should contain locally used password for the postgres container
    germanet_password: str = "xxx"

settings = Settings()