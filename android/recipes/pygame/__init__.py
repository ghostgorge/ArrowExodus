"""pygame 2.6.1 的 python-for-android 配方。

p4a 自带的配方停在 2.1.0，编不过 Python 3.11。这里换成 PyPI 的正式源码包。
官方的安卓模块清单漏了两个 SIMD 源文件：编得过，但 x86_64 和 arm64 上一打开就闪退，
这里照桌面版的清单补上。
"""
from os.path import join

from pythonforandroid.recipe import CompiledComponentsPythonRecipe
from pythonforandroid.toolchain import current_directory


class PygameRecipe(CompiledComponentsPythonRecipe):
    version = "2.6.1"
    url = ("https://files.pythonhosted.org/packages/49/cc/"
           "08bba60f00541f62aaa252ce0cfbd60aebd04616c0b9574f755b583e45ae/"
           "pygame-{version}.tar.gz")
    sha256sum = "56fb02ead529cee00d415c3e007f75e0780c655909aaa8e8bf616ee09c9feb1f"
    site_packages_name = "pygame"
    name = "pygame"
    depends = ["sdl2", "sdl2_image", "sdl2_mixer", "sdl2_ttf", "setuptools",
               "jpeg", "png"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def prebuild_arch(self, arch):
        super().prebuild_arch(arch)
        with current_directory(self.get_build_dir(arch.arch)):
            with open(join("buildconfig", "Setup.Android.SDL2.in")) as f:
                template = f.read()
            old = "surface src_c/surface.c"
            assert old in template
            template = template.replace(
                old, "surface src_c/simd_blitters_sse2.c src_c/simd_blitters_avx2.c "
                     "src_c/surface.c")
            png = self.get_recipe("png", self.ctx).get_build_dir(arch.arch)
            jpeg = self.get_recipe("jpeg", self.ctx).get_build_dir(arch.arch)

            def inc(name):
                dirs = self.get_recipe(name, self.ctx).get_include_dirs(arch)
                return " ".join("-I" + d for d in dirs)

            build = self.ctx.bootstrap.build_dir
            text = template.format(
                sdl_includes=" ".join([
                    "-I" + join(build, "jni", "SDL", "include"),
                    "-L" + join(build, "libs", str(arch)),
                    "-L" + join(png, ".libs"), "-L" + jpeg,
                    "-L" + arch.ndk_lib_dir_versioned]),
                sdl_ttf_includes="-I" + join(build, "jni", "SDL2_ttf"),
                sdl_image_includes=inc("sdl2_image"),
                sdl_mixer_includes=inc("sdl2_mixer"),
                jpeg_includes="-I" + jpeg, png_includes="-I" + png,
                freetype_includes="")
            with open("Setup", "w") as f:
                f.write(text)

    def get_recipe_env(self, arch):
        env = super().get_recipe_env(arch)
        env["USE_SDL2"] = "1"
        env["PYGAME_CROSS_COMPILE"] = "TRUE"
        env["PYGAME_ANDROID"] = "TRUE"
        return env


recipe = PygameRecipe()
