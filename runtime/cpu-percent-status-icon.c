/* CPU percentage status icon for Phosh 0.55 on the B8000-F.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

#include <gio/gio.h>
#include <stdint.h>
#include <stdio.h>

/* These symbols are provided by the installed Phosh and GTK runtime.  Only
 * GLib development headers are needed to compile this small plugin. */
typedef struct _GtkWidget GtkWidget;
extern GType phosh_status_icon_get_type (void);
extern GtkWidget *gtk_label_new (const char *text);
extern void gtk_widget_show (GtkWidget *widget);

#define EXTENSION_POINT "phosh-status-icon-widget"
#define PLUGIN_ID "b8000-cpu-percent-status-icon"
#define TYPE_NAME "B8000CpuPercentStatusIcon"
#define SAMPLE_SECONDS 2

typedef struct {
  GtkWidget *label;
  guint timer;
  uint64_t previous_total;
  uint64_t previous_idle;
} Meter;

static void (*parent_dispose) (GObject *object);

static gboolean
read_cpu (uint64_t *total, uint64_t *idle_total)
{
  FILE *fp = fopen ("/proc/stat", "r");
  char cpu[8];
  unsigned long long user = 0, nice = 0, system = 0, idle = 0;
  unsigned long long iowait = 0, irq = 0, softirq = 0, steal = 0;
  int fields;

  if (!fp)
    return FALSE;
  fields = fscanf (fp, "%7s %llu %llu %llu %llu %llu %llu %llu %llu",
                   cpu, &user, &nice, &system, &idle, &iowait,
                   &irq, &softirq, &steal);
  fclose (fp);
  if (fields < 5 || g_strcmp0 (cpu, "cpu") != 0)
    return FALSE;

  *idle_total = idle + iowait;
  *total = user + nice + system + *idle_total + irq + softirq + steal;
  return TRUE;
}

static gboolean
update_meter (gpointer data)
{
  GObject *widget = G_OBJECT (data);
  Meter *meter = g_object_get_data (widget, "b8000-cpu-meter");
  uint64_t total, idle;
  char text[16];

  if (!read_cpu (&total, &idle)) {
    g_object_set (meter->label, "label", "CPU ?%", NULL);
    return G_SOURCE_CONTINUE;
  }

  if (meter->previous_total && total > meter->previous_total) {
    uint64_t elapsed = total - meter->previous_total;
    uint64_t idle_elapsed = idle >= meter->previous_idle
                          ? idle - meter->previous_idle : 0;
    unsigned int percent = (unsigned int) ((100 * (elapsed - MIN (elapsed, idle_elapsed))
                                           + elapsed / 2) / elapsed);
    g_snprintf (text, sizeof text, "CPU %u%%", percent);
    g_object_set (meter->label, "label", text, NULL);
  }

  meter->previous_total = total;
  meter->previous_idle = idle;
  return G_SOURCE_CONTINUE;
}

static void
meter_dispose (GObject *object)
{
  Meter *meter = g_object_get_data (object, "b8000-cpu-meter");
  if (meter && meter->timer) {
    g_source_remove (meter->timer);
    meter->timer = 0;
  }
  parent_dispose (object);
}

static void
meter_class_init (gpointer klass, gpointer unused)
{
  GObjectClass *object_class = G_OBJECT_CLASS (klass);
  GObjectClass *parent_class = G_OBJECT_CLASS (g_type_class_peek_parent (klass));
  (void) unused;
  parent_dispose = parent_class->dispose;
  object_class->dispose = meter_dispose;
}

static void
meter_instance_init (GTypeInstance *instance, gpointer unused)
{
  GObject *object = G_OBJECT (instance);
  Meter *meter = g_new0 (Meter, 1);
  (void) unused;

  meter->label = gtk_label_new ("CPU --%");
  g_object_set (meter->label, "width-chars", 8, NULL);
  gtk_widget_show (meter->label);
  g_object_set_data_full (object, "b8000-cpu-meter", meter, g_free);
  g_object_set (object,
                "extra_widget", meter->label,
                "pixel-size", 0u,
                "priority", 12,
                NULL);
  gtk_widget_show ((GtkWidget *) instance);

  update_meter (object);
  meter->timer = g_timeout_add_seconds (SAMPLE_SECONDS, update_meter, object);
}

G_MODULE_EXPORT void
g_io_module_load (GIOModule *module)
{
  GTypeQuery parent;
  GTypeInfo info = { 0 };
  GType type;
  GIOExtensionPoint *point;

  g_type_module_use (G_TYPE_MODULE (module));
  type = g_type_from_name (TYPE_NAME);
  if (!type) {
    g_type_query (phosh_status_icon_get_type (), &parent);
    info.class_size = parent.class_size;
    info.class_init = meter_class_init;
    info.instance_size = parent.instance_size;
    info.instance_init = meter_instance_init;
    type = g_type_register_static (parent.type, TYPE_NAME, &info, 0);
  }
  point = g_io_extension_point_lookup (EXTENSION_POINT);
  if (type && point && !g_io_extension_point_get_extension_by_name (point, PLUGIN_ID))
    g_io_extension_point_implement (EXTENSION_POINT, type, PLUGIN_ID, 10);
}

G_MODULE_EXPORT void
g_io_module_unload (GIOModule *module)
{
  (void) module;
}

G_MODULE_EXPORT char **
g_io_phosh_plugin_b8000_cpu_percent_status_icon_query (void)
{
  char *points[] = { EXTENSION_POINT, NULL };
  return g_strdupv (points);
}
