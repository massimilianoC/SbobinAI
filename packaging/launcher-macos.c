/* SbobinAI.app and Uninstall SbobinAI.app: run the private Python inside this process.
 *
 * Python runs in-process, not as a child, so macOS shows the app's own name and icon.
 * Nothing outside the app is searched: no system Python, no PATH, no PYTHON* variable.
 */
#include <dlfcn.h>
#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern char **environ;

static void parent(char *path) {
    char *slash = strrchr(path, '/');
    if (slash) *slash = '\0';
}

static void drop_python_variables(void) {
    for (char **item = environ; *item;) {
        if (strncmp(*item, "PYTHON", 6) == 0 && strchr(*item, '=')) {
            char name[256];
            size_t length = (size_t)(strchr(*item, '=') - *item);
            if (length < sizeof name) {
                memcpy(name, *item, length);
                name[length] = '\0';
                unsetenv(name);
                item = environ; /* the array moved */
                continue;
            }
        }
        item++;
    }
}

int main(int argc, char **argv) {
    char raw[PATH_MAX], app[PATH_MAX], python[PATH_MAX], library[PATH_MAX];
    uint32_t size = sizeof raw;
    if (_NSGetExecutablePath(raw, &size) != 0 || !realpath(raw, app)) return 1;
    parent(app); /* MacOS */
    parent(app); /* Contents */
    parent(app); /* the bundle */
    int uninstall = strstr(strrchr(app, '/') + 1, "Uninstall") != NULL;
    if (uninstall) {
        parent(app);
        strlcat(app, "/SbobinAI.app", sizeof app);
    }
    snprintf(python, sizeof python, "%s/Contents/Resources/python/bin/python" PYTHON_VERSION, app);
    snprintf(library, sizeof library,
             "%s/Contents/Resources/python/lib/libpython" PYTHON_VERSION ".dylib", app);
    drop_python_variables();
    setenv("PYTHONDONTWRITEBYTECODE", "1", 1);
    void *handle = dlopen(library, RTLD_NOW | RTLD_GLOBAL);
    int (*run)(int, char **) = handle ? (int (*)(int, char **))dlsym(handle, "Py_BytesMain") : NULL;
    if (!run) {
        fprintf(stderr, "SbobinAI is incomplete: %s\n", dlerror());
        return 1;
    }
    char *fixed[] = {python, "-I", "-B", "-X", "utf8", "-m", "audio_transcript.desktop.packaged"};
    int count = (int)(sizeof fixed / sizeof *fixed);
    char **full = calloc((size_t)(count + argc + 2), sizeof *full);
    if (!full) return 1;
    int n = 0;
    for (; n < count; n++) full[n] = fixed[n];
    if (uninstall) full[n++] = "--uninstall";
    for (int i = 1; i < argc; i++) full[n++] = argv[i];
    return run(n, full);
}
