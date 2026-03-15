FROM dorowu/ubuntu-desktop-lxde-vnc:focal-arm64

RUN curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.4/install.sh | bash
# 不知道为什么装不上，只能开了镜像再手动装了
# ENV NVM_DIR=/root/.nvm
# RUN . $NVM_DIR/nvm.sh && nvm install --lts
# RUN . $NVM_DIR/nvm.sh && npm i @qwen-code/qwen-code@latest -g
# RUN . $NVM_DIR/nvm.sh && npm install -g @anthropic-ai/claude-code
