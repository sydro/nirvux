// SPDX-License-Identifier: GPL-3.0-only
/* GTK3 module loaded only by Squeekboard. Adds a button inside its window. */

typedef struct _GtkWidget GtkWidget;
typedef struct _GtkWindow GtkWindow;
typedef struct _GtkBin GtkBin;
typedef struct _GtkContainer GtkContainer;
typedef struct _GtkOverlay GtkOverlay;
typedef struct _GList GList;
struct _GList { void *data; GList *next; GList *prev; };

extern unsigned int g_timeout_add(unsigned int interval, int (*func)(void *), void *data);
extern void g_list_free(GList *list);
extern void *g_object_ref(void *object);
extern void g_object_unref(void *object);
extern int g_spawn_command_line_async(const char *command_line, void **error);
extern void g_printerr(const char *format, ...);
extern GList *gtk_window_list_toplevels(void);
extern const char *gtk_window_get_title(GtkWindow *window);
extern GtkWidget *gtk_bin_get_child(GtkBin *bin);
extern void gtk_container_remove(GtkContainer *container, GtkWidget *widget);
extern void gtk_container_add(GtkContainer *container, GtkWidget *widget);
extern GtkWidget *gtk_overlay_new(void);
extern void gtk_overlay_add_overlay(GtkOverlay *overlay, GtkWidget *widget);
extern GtkWidget *gtk_button_new_from_icon_name(const char *icon_name, int size);
extern void gtk_widget_set_name(GtkWidget *widget, const char *name);
extern void gtk_widget_set_can_focus(GtkWidget *widget, int can_focus);
extern void gtk_widget_set_size_request(GtkWidget *widget, int width, int height);
extern void gtk_widget_set_halign(GtkWidget *widget, int align);
extern void gtk_widget_set_valign(GtkWidget *widget, int align);
extern void gtk_widget_set_margin_end(GtkWidget *widget, int margin);
extern void gtk_widget_show_all(GtkWidget *widget);
extern unsigned long g_signal_connect_data(void *instance, const char *signal,
    void (*callback)(void), void *data, void (*destroy_data)(void *, void *), int flags);

static int same_string(const char *a, const char *b)
{
    if (!a || !b) return 0;
    while (*a && *b && *a == *b) { a++; b++; }
    return *a == *b;
}

static void hide_clicked(GtkWidget *button, void *data)
{
    (void)button;
    (void)data;
    g_printerr("B8000_SQUEEKBOARD_HIDE_CLICKED\n");
    g_spawn_command_line_async(
        "/usr/bin/gdbus call --session --dest sm.puri.OSK0 "
        "--object-path /sm/puri/OSK0 --method sm.puri.OSK0.SetVisible false",
        (void *)0);
}

static int insert_button(void *data)
{
    (void)data;
    GList *windows = gtk_window_list_toplevels();
    int done = 0;
    for (GList *item = windows; item; item = item->next) {
        GtkWidget *window = item->data;
        if (!same_string(gtk_window_get_title((GtkWindow *)window), "Squeekboard"))
            continue;
        GtkWidget *keyboard = gtk_bin_get_child((GtkBin *)window);
        if (!keyboard)
            break;
        g_object_ref(keyboard);
        gtk_container_remove((GtkContainer *)window, keyboard);
        GtkWidget *overlay = gtk_overlay_new();
        gtk_container_add((GtkContainer *)overlay, keyboard);
        g_object_unref(keyboard);
        gtk_container_add((GtkContainer *)window, overlay);
        GtkWidget *button = gtk_button_new_from_icon_name("go-down-symbolic", 4);
        gtk_widget_set_name(button, "b8000-osk-hide");
        gtk_widget_set_can_focus(button, 0);
        gtk_widget_set_size_request(button, 56, 56);
        gtk_widget_set_halign(button, 2); /* GTK_ALIGN_END */
        gtk_widget_set_valign(button, 3); /* GTK_ALIGN_CENTER */
        gtk_widget_set_margin_end(button, 80);
        gtk_overlay_add_overlay((GtkOverlay *)overlay, button);
        g_signal_connect_data(button, "clicked", (void (*)(void))hide_clicked,
                              (void *)0, (void *)0, 0);
        gtk_widget_show_all(overlay);
        g_printerr("B8000_SQUEEKBOARD_HIDE_READY\n");
        done = 1;
        break;
    }
    g_list_free(windows);
    return !done;
}

__attribute__((visibility("default")))
void gtk_module_init(int *argc, char ***argv)
{
    (void)argc;
    (void)argv;
    g_printerr("B8000_SQUEEKBOARD_HIDE_MODULE_LOADED\n");
    g_timeout_add(100, insert_button, (void *)0);
}
