pipeline {
    agent {
        node {
            label 'built-in'
            customWorkspace '/var/demo/workspace'
        }
    }

    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
    }

    environment {
        APP_PORT = '8000'
    }

    stages {

        stage('Checkout Code') {
            steps {
                checkout scm
            }
        }

        stage('Install Dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv

                    .venv/bin/pip install -r requirements.txt
                '''
            }
        }

        stage('Stop Existing Application') {
            steps {
                sh '''
                    if [ -f fastapi.pid ]; then
                        kill $(cat fastapi.pid) 2>/dev/null || true
                        rm -f fastapi.pid
                        sleep 2
                    fi
                '''
            }
        }

        stage('Run FastAPI') {
            steps {
                sh '''
                    JENKINS_NODE_COOKIE=dontKillMe \
                    nohup .venv/bin/python -m uvicorn app.main:app \
                        --host 0.0.0.0 \
                        --port $APP_PORT \
                        > fastapi.log 2>&1 < /dev/null &

                    echo $! > fastapi.pid
                '''
            }
        }

        stage('Verify Application') {
            steps {
                sh '''
                    curl --fail \
                        --retry 10 \
                        --retry-connrefused \
                        --retry-delay 2 \
                        http://localhost:$APP_PORT/
                '''
            }
        }
    }

    post {
        success {
            echo 'FastAPI is running successfully!'
        }

        failure {
            sh 'cat fastapi.log || true'
        }
    }
}
