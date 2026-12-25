.PHONY: cluster-up cluster-down tf-apply run-pipeline test-all

cluster-up:
    kind create cluster --name banking-ledger || true
    kubectl apply -k infra/k8s/overlays/local

cluster-down:
    kind delete cluster --name banking-ledger

tf-apply:
    cd infra/terraform/environments/local && terraform init && terraform apply -auto-approve

run-pipeline:
    python src/ingestion/banking_faker_producer.py
    python src/spark_jobs/silver_pii_masking.py
    cd dbt_warehouse && dbt build --profiles-dir .

test-all:
    pytest tests/ -v
    checkov -d infra/terraform/
