<template>
  <div class="desktop">
    <div class="wallpaper" />
    <div class="blob blob-a" />
    <div class="blob blob-b" />
  </div>
</template>

<style scoped>
.desktop {
  position: fixed;
  inset: 0;
  overflow: hidden;
}

.wallpaper {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(155deg, #d7e6ff 0%, #e6e1ff 42%, #ffe4ef 78%, #fff1dc 100%);
}

.blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(70px);
  opacity: 0.7;
}

.blob-a {
  width: 46vw;
  height: 46vw;
  left: -12vw;
  top: -14vw;
  background: rgba(116, 160, 255, 0.55);
}

.blob-b {
  width: 40vw;
  height: 40vw;
  right: -10vw;
  bottom: -12vw;
  background: rgba(255, 160, 200, 0.5);
}
</style>
