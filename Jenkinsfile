// Ajrak House CI/CD: fetch -> build -> unit test -> images -> functional test -> Kubernetes -> monitoring -> cleanup.
// Needs Jenkins credential "dockerhub" (username + access token) and REGISTRY set to that DockerHub user. Minikube runs as the jenkins user.
def SERVICES = ['catalog-service': 'ajrak-catalog', 'orders-service': 'ajrak-orders', 'frontend': 'ajrak-frontend']

pipeline {
  agent any
  triggers { githubPush() }
  options {
    skipDefaultCheckout()   // Code Fetch does a clean checkout itself
    timestamps()
    buildDiscarder(logRotator(numToKeepStr: '15'))
    timeout(time: 3, unit: 'HOURS')
  }
  parameters {
    string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '20',
           description: 'How long the app and monitoring stay up for checking before the Cleanup stage removes them')
  }
  environment {
    REGISTRY = 'hassam800'   // DockerHub account the images are pushed to
    TAG = "build-${env.BUILD_NUMBER}"
    PIP_CACHE_DIR = "${env.WORKSPACE}/.pip-cache"
    COMPOSE_PROJECT_NAME = "ajrak-ci-${env.BUILD_NUMBER}"
  }

  stages {
    stage('Code Fetch') {
      steps {
        cleanWs()   // no reports or screenshots left over from an earlier build
        script {
          def scm = checkout scm       // with skipDefaultCheckout the git variables come from here
          env.GIT_BRANCH = scm.GIT_BRANCH
          env.GIT_COMMIT = scm.GIT_COMMIT
        }
        sh '''
          echo "Repository : $(git config --get remote.origin.url)"
          echo "Branch     : ${GIT_BRANCH}"
          echo "Commit     : $(git log -1 --format='%h %s (%an, %ad)' --date=short)"
          echo "Checkout   : $(git status --short | wc -l) changed files in workspace, HEAD $(git rev-parse --short HEAD)"
          ls -1
        '''
      }
    }

    stage('Code Build') {
      // Each service's dependencies are installed inside a python:3.12 container (Docker as the build agent).
      parallel {
        stage('Build catalog-service') {
          agent { docker { image 'python:3.12-slim'; reuseNode true } }
          steps { dir('catalog-service') { sh 'python -m venv .venv && .venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt && .venv/bin/python -m compileall -q app.py && .venv/bin/python -c "import app; print(\'catalog-service builds OK\')"' } }
        }
        stage('Build orders-service') {
          agent { docker { image 'python:3.12-slim'; reuseNode true } }
          steps { dir('orders-service') { sh 'python -m venv .venv && .venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt && .venv/bin/python -m compileall -q app.py && .venv/bin/python -c "import app; print(\'orders-service builds OK\')"' } }
        }
        stage('Build frontend') {
          agent { docker { image 'python:3.12-slim'; reuseNode true } }
          steps { dir('frontend') { sh 'python -m venv .venv && .venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt && .venv/bin/python -m compileall -q app.py && .venv/bin/python -c "import app; print(\'frontend builds OK\')"' } }
        }
      }
    }

    stage('Unit Test') {
      agent { docker { image 'python:3.12-slim'; reuseNode true } }
      steps {
        script {
          SERVICES.keySet().each { svc ->
            dir(svc) { sh ".venv/bin/python -m pytest -v -p no:cacheprovider --junitxml=reports/${svc}-junit.xml tests" }
          }
        }
      }
      post { always { junit testResults: 'catalog-service/reports/*.xml,orders-service/reports/*.xml,frontend/reports/*.xml', allowEmptyResults: false } }
    }

    stage('Docker Image') {
      steps {
        script {
          SERVICES.each { dirName, image ->
            def img = docker.build("${REGISTRY}/${image}:${TAG}", "--label org.opencontainers.image.revision=${env.GIT_COMMIT} ${dirName}")
            docker.withRegistry('https://index.docker.io/v1/', 'dockerhub') {   // credential: DockerHub access token
              img.push()            // build-N
              img.push('latest')
            }
          }
        }
        sh 'docker images --filter "reference=${REGISTRY}/ajrak-*" --format "table {{.Repository}}\\t{{.Tag}}\\t{{.Size}}"'
      }
    }

    stage('Functional Test') {
      steps {
        sh '''
          FRONTEND_PORT=18000 docker compose up -d --wait --wait-timeout 180
          mkdir -p functional-tests/reports functional-tests/screenshots
          docker run --rm --network ${COMPOSE_PROJECT_NAME}_default -u $(id -u):$(id -g) \
            -e HOME=/tmp -e PIP_CACHE_DIR=/t/.pip-cache -e BASE_URL=http://frontend:8000 -e SELENIUM_URL=http://selenium:4444 \
            -v "$WORKSPACE/functional-tests":/t -w /t python:3.12-slim sh -c \
            'python -m venv /tmp/v && /tmp/v/bin/pip install -q -r requirements.txt && /tmp/v/bin/python -m pytest -v -p no:cacheprovider \
               --junitxml=reports/functional-junit.xml --html=reports/functional-report.html --self-contained-html'
        '''
      }
      post {
        always {
          junit testResults: 'functional-tests/reports/functional-junit.xml', allowEmptyResults: false
          publishHTML(target: [reportDir: 'functional-tests/reports', reportFiles: 'functional-report.html',
                               reportName: 'Selenium Report', keepAll: true, alwaysLinkToLastBuild: true, allowMissing: true])
          archiveArtifacts artifacts: 'functional-tests/screenshots/*.png', allowEmptyArchive: true
          sh 'docker compose down -v --remove-orphans || true'
        }
      }
    }

    stage('Kubernetes Deployment') {
      steps {
        sh '''
          kubectl apply -f k8s/namespace.yaml
          # Secrets are generated once on the cluster and never stored in git.
          # The value is piped, never put on a command line, so it does not show up in the build log.
          kubectl -n ajrak get secret postgres-auth >/dev/null 2>&1 || \
            openssl rand -hex 16 | tr -d '\n' | kubectl -n ajrak create secret generic postgres-auth --from-file=password=/dev/stdin
          mkdir -p rendered
          for f in postgres services hpa; do
            sed -e "s#__REGISTRY__#${REGISTRY}#g" -e "s#__TAG__#${TAG}#g" k8s/$f.yaml > rendered/$f.yaml
          done
          kubectl apply -f rendered/
          kubectl -n ajrak rollout status deployment/postgres --timeout=180s
          for d in catalog-service orders-service frontend; do kubectl -n ajrak rollout status deployment/$d --timeout=240s; done

          echo "--- Deployed objects"
          kubectl -n ajrak get deployments,pods,services,hpa -o wide
          kubectl get pv ajrak-postgres-pv; kubectl -n ajrak get pvc
          echo "--- Images in use"
          kubectl -n ajrak get deployments -o custom-columns=NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image

          # Browser access from outside the EC2 host (kept alive after the build step ends).
          pkill -f "port-forward.*svc/frontend" || true
          JENKINS_NODE_COOKIE=dontKillMe nohup kubectl -n ajrak port-forward --address 0.0.0.0 svc/frontend 8000:8000 > pf-frontend.log 2>&1 &
          for i in $(seq 20); do curl -sf localhost:8000/healthz && break; sleep 2; done
          echo; curl -sf localhost:8000/api/products | head -c 200; echo
        '''
      }
    }

    stage('Monitoring') {
      steps {
        sh '''
          kubectl apply -f monitoring/prometheus.yaml -f monitoring/kube-state-metrics.yaml
          kubectl -n monitoring get secret grafana-admin >/dev/null 2>&1 || \
            openssl rand -hex 12 | tr -d '\n' | kubectl -n monitoring create secret generic grafana-admin --from-file=password=/dev/stdin
          kubectl apply -f monitoring/grafana.yaml
          for d in prometheus kube-state-metrics grafana; do kubectl -n monitoring rollout status deployment/$d --timeout=240s; done
          kubectl -n monitoring get pods,services

          pkill -f "port-forward.*svc/(prometheus|grafana)" || true
          JENKINS_NODE_COOKIE=dontKillMe nohup kubectl -n monitoring port-forward --address 0.0.0.0 svc/prometheus 9090:9090 > pf-prometheus.log 2>&1 &
          JENKINS_NODE_COOKIE=dontKillMe nohup kubectl -n monitoring port-forward --address 0.0.0.0 svc/grafana 3000:3000 > pf-grafana.log 2>&1 &
          sleep 30
          echo "--- Prometheus scrape targets"
          curl -s localhost:9090/api/v1/targets | python3 -c 'import json,sys; [print(t["labels"]["job"].ljust(20), t["health"], t["scrapeUrl"]) for t in json.load(sys.stdin)["data"]["activeTargets"]]'

          echo "--- Short Locust run so the dashboards have traffic"
          mkdir -p load-tests/reports
          docker run --rm --network host -u $(id -u):$(id -g) -v "$WORKSPACE/load-tests":/mnt/locust locustio/locust:2.32.4 \
            -f /mnt/locust/locustfile.py --headless -u 20 -r 5 -t 60s --host http://localhost:8000 \
            --csv /mnt/locust/reports/pipeline --html /mnt/locust/reports/pipeline.html --only-summary
        '''
      }
      post {
        always {
          publishHTML(target: [reportDir: 'load-tests/reports', reportFiles: 'pipeline.html', reportName: 'Locust Report',
                               keepAll: true, alwaysLinkToLastBuild: true, allowMissing: true])
          archiveArtifacts artifacts: 'load-tests/reports/*', allowEmptyArchive: true
        }
      }
    }

    stage('Cleanup') {
      steps {
        echo "Application: http://<EC2-IP>:8000  Grafana: http://<EC2-IP>:3000  Prometheus: http://<EC2-IP>:9090"
        echo "Waiting ${params.CLEANUP_DELAY_MINUTES} minutes before cleanup so the deployment can be checked"
        sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
        sh '''
          pkill -f "kubectl.*port-forward" || true
          kubectl delete namespace ajrak monitoring --ignore-not-found --wait=true --timeout=180s
          kubectl delete pv ajrak-postgres-pv --ignore-not-found
          kubectl delete clusterrole,clusterrolebinding ajrak-prometheus ajrak-kube-state-metrics --ignore-not-found
          minikube ssh -- sudo rm -rf /data/ajrak-postgres || true

          docker ps -aq --filter "label=com.docker.compose.project=${COMPOSE_PROJECT_NAME}" | xargs -r docker rm -f
          docker images --filter "reference=${REGISTRY}/ajrak-*" -q | sort -u | xargs -r docker rmi -f
          docker image prune -f

          echo "--- After cleanup"
          kubectl get all,pvc -n ajrak 2>&1 | head -3; kubectl get pv | grep ajrak || echo "no ajrak PV left"
          docker images | grep ajrak || echo "no ajrak images left"
        '''
      }
    }
  }

  post {
    success { echo "Pipeline finished: images ${env.REGISTRY}/ajrak-*:${env.TAG}" }
    failure { echo 'Pipeline failed: later stages were skipped. See the failing stage log above.' }
  }
}
