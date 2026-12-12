/* RAM percentage status icon for Phosh 0.55 on the B8000-F.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */

#include <gio/gio.h>
#include <stdio.h>

/* Provided by the installed Phosh and GTK runtime. */
typedef struct _GtkWidget GtkWidget;
extern GType phosh_status_icon_get_type (void);
extern GtkWidget *gtk_label_new (const char *text);
extern void gtk_widget_show (GtkWidget *widget);

#define EXTENSION_POINT "phosh-status-icon-widget"
#define PLUGIN_ID "b8000-ram-percent-status-icon"
#define TYPE_NAME "B8000RamPercentStatusIcon"
#define SAMPLE_SECONDS 2

typedef struct {
  GtkWidget *label;
  guint timer;
} Meter;

static void (*parent_dispose) (GObject *object);

static gboolean
read_ram_percent (unsigned int *percent)
{
  FILE *fp = fopen ("/proc/meminfo", "r");
  char line[128];
  unsigned long long total = 0, available = 0, value;
  gboolean have_total = FALSE, have_available = FALSE;

  if (!fp)
    return FALSE;
  while (fgets (line, sizeof line, fp)) {
    if (sscanf (line, "MemTotal: %llu kB", &value) == 1) {
      total = value;
      have_total = TRUE;
    } else if (sscanf (line, "MemAvailable: %llu kB", &value) == 1) {
      available = value;
      have_available = TRUE;
    }
  }
  fclose (fp);
  if (!have_total || !have_available || !total || available > total)
    return FALSE;
  *percent = (unsigned int) ((100 * (total - available) + total / 2) / total);
  return TRUE;
}

static gboolean
update_meter (gpointer data)
{
  GObject *widget = G_OBJECT (data);
  Meter *meter = g_object_get_data (widget, "b8000-ram-meter");
  unsigned int percent;
  char text[16];

  if (!read_ram_percent (&percent)) {
    g_object_set (meter->label, "label", "RAM ?%", NULL);
    return G_SOURCE_CONTINUE;
  }
  g_snprintf (text, sizeof text, "RAM %u%%", percent);
  g_object_set (meter->label, "label", text, NULL);
  return G_SOURCE_CONTINUE;
}

static void
meter_dispose (GObject *object)
{
  Meter *meter = g_object_get_data (object, "b8000-ram-meter");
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

  meter->label = gtk_label_new ("RAM --%");
  g_object_set (meter->label, "width-chars", 8, NULL);
  gtk_widget_show (meter->label);
  g_object_set_data_full (object, "b8000-ram-meter", meter, g_free);
  g_object_set (object,
                "extra_widget", meter->label,
                "pixel-size", 0u,
                "priority", 11,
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
g_io_phosh_plugin_b8000_ram_percent_status_icon_query (void)
{
  char *points[] = { EXTENSION_POINT, NULL };
  return g_strdupv (points);
}
