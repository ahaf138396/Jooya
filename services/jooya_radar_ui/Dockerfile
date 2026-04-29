FROM node:20-alpine

WORKDIR /app

ARG VITE_BASE_URL=""
ENV VITE_BASE_URL=$VITE_BASE_URL

COPY package.json ./
RUN npm config set registry https://package-mirror.liara.ir/repository/npm/ --global
RUN npm install


COPY . .
RUN npm run generate:types
RUN npm run build

EXPOSE 4173
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "4173"]
