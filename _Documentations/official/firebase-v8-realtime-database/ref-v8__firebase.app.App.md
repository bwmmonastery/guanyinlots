# firebase. app. App

Source: https://firebase.google.com/docs/reference/js/v8/firebase.app.App
Fetched: 2026-10-25


# 

  * [firebase](/docs/reference/js/v8/firebase).
  * [app](/docs/reference/js/v8/firebase.app).
  * App

A Firebase App holds the initialization information for a collection of services.

Do not call this constructor directly. Instead, use [`firebase.initializeApp()`](/docs/reference/js/v8/firebase#initializeapp) to create an app.

## Index

### Properties

  * [automaticDataCollectionEnabled](/docs/reference/js/v8/firebase.app.App#automaticdatacollectionenabled)
  * [name](/docs/reference/js/v8/firebase.app.App#name)
  * [options](/docs/reference/js/v8/firebase.app.App#options)

### Methods

  * [analytics](/docs/reference/js/v8/firebase.app.App#analytics)
  * [appCheck](/docs/reference/js/v8/firebase.app.App#appcheck)
  * [auth](/docs/reference/js/v8/firebase.app.App#auth)
  * [database](/docs/reference/js/v8/firebase.app.App#database)
  * [delete](/docs/reference/js/v8/firebase.app.App#delete)
  * [firestore](/docs/reference/js/v8/firebase.app.App#firestore)
  * [functions](/docs/reference/js/v8/firebase.app.App#functions)
  * [installations](/docs/reference/js/v8/firebase.app.App#installations)
  * [messaging](/docs/reference/js/v8/firebase.app.App#messaging)
  * [performance](/docs/reference/js/v8/firebase.app.App#performance)
  * [remoteConfig](/docs/reference/js/v8/firebase.app.App#remoteconfig)
  * [storage](/docs/reference/js/v8/firebase.app.App#storage)

## Properties

### automaticDataCollectionEnabled

automaticDataCollectionEnabled: boolean

The settable config flag for GDPR opt-in/opt-out

### name

name: string

The (read-only) name for this app.

The default app's name is `"[DEFAULT]"`.

example

    // The default app's name is "[DEFAULT]"
    firebase.initializeApp(defaultAppConfig);
    console.log(firebase.app().name);  // "[DEFAULT]"

example

    // A named app's name is what you provide to initializeApp()
    var otherApp = firebase.initializeApp(otherAppConfig, "other");
    console.log(otherApp.name);  // "other"

### options

options: Object

The (read-only) configuration options for this app. These are the original parameters given in [`firebase.initializeApp()`](/docs/reference/js/v8/firebase#initializeapp).

example

    var app = firebase.initializeApp(config);
    console.log(app.options.databaseURL === config.databaseURL);  // true

## Methods

### analytics

  * analytics ( ) :  [ Analytics ](/docs/reference/js/v8/firebase.analytics.Analytics)
  * Gets the [`Analytics`](/docs/reference/js/v8/firebase.analytics.Analytics) service for the current app. If the current app is not the default one, throws an error.

The Analytics SDK does not work in a Node.js environment.

example

        const analytics = app.analytics();
        // The above is shorthand for:
        // const analytics = firebase.analytics(app);

#### Returns [Analytics](/docs/reference/js/v8/firebase.analytics.Analytics)

### appCheck

  * appCheck ( ) :  [ AppCheck ](/docs/reference/js/v8/firebase.appcheck.AppCheck)
  * #### Returns [AppCheck](/docs/reference/js/v8/firebase.appcheck.AppCheck)

### auth

  * auth ( ) :  [ Auth ](/docs/reference/js/v8/firebase.auth.Auth)
  * Gets the [`Auth`](/docs/reference/js/v8/firebase.auth.Auth) service for the current app.

example

        var auth = app.auth();
        // The above is shorthand for:
        // var auth = firebase.auth(app);

#### Returns [Auth](/docs/reference/js/v8/firebase.auth.Auth)

### database

  * database ( url  ? :  string ) :  [ Database ](/docs/reference/js/v8/firebase.database.Database)
  * Gets the [`Database`](/docs/reference/js/v8/firebase.database.Database) service for the current app.

example

        var database = app.database();
        // The above is shorthand for:
        // var database = firebase.database(app);

#### Parameters

    * ##### Optional url: string

#### Returns [Database](/docs/reference/js/v8/firebase.database.Database)

### delete

  * delete ( ) :  Promise < any >
  * Renders this app unusable and frees the resources of all associated services.

example

        app.delete()
          .then(function() {
            console.log("App deleted successfully");
          })
          .catch(function(error) {
            console.log("Error deleting app:", error);
          });

#### Returns Promise<any>

### firestore

  * firestore ( ) :  [ Firestore ](/docs/reference/js/v8/firebase.firestore.Firestore)
  * #### Returns [Firestore](/docs/reference/js/v8/firebase.firestore.Firestore)

### functions

  * functions ( regionOrCustomDomain  ? :  string ) :  [ Functions ](/docs/reference/js/v8/firebase.functions.Functions)
  * #### Parameters

    * ##### Optional regionOrCustomDomain: string

#### Returns [Functions](/docs/reference/js/v8/firebase.functions.Functions)

### installations

  * installations ( ) :  [ Installations ](/docs/reference/js/v8/firebase.installations.Installations)
  * Gets the [`Installations`](/docs/reference/js/v8/firebase.installations.Installations) service for the current app.

The Installations SDK does not work in a Node.js environment.

example

        const installations = app.installations();
        // The above is shorthand for:
        // const installations = firebase.installations(app);

#### Returns [Installations](/docs/reference/js/v8/firebase.installations.Installations)

### messaging

  * messaging ( ) :  [ Messaging ](/docs/reference/js/v8/firebase.messaging.Messaging)
  * Gets the [`Messaging`](/docs/reference/js/v8/firebase.messaging.Messaging) service for the current app.

The Messaging SDK does not work in a Node.js environment.

example

        var messaging = app.messaging();
        // The above is shorthand for:
        // var messaging = firebase.messaging(app);

#### Returns [Messaging](/docs/reference/js/v8/firebase.messaging.Messaging)

### performance

  * performance ( ) :  [ Performance ](/docs/reference/js/v8/firebase.performance.Performance)
  * Gets the [`Performance`](/docs/reference/js/v8/firebase.performance.Performance) service for the current app. If the current app is not the default one, throws an error.

The Performance SDK does not work in a Node.js environment.

example

        const perf = app.performance();
        // The above is shorthand for:
        // const perf = firebase.performance(app);

#### Returns [Performance](/docs/reference/js/v8/firebase.performance.Performance)

### remoteConfig

  * remoteConfig ( ) :  [ RemoteConfig ](/docs/reference/js/v8/firebase.remoteconfig.RemoteConfig)
  * Gets the [`RemoteConfig`](/docs/reference/js/v8/firebase.remoteconfig.RemoteConfig) instance.

The Remote Config SDK does not work in a Node.js environment.

example

        const rc = app.remoteConfig();
        // The above is shorthand for:
        // const rc = firebase.remoteConfig(app);

#### Returns [RemoteConfig](/docs/reference/js/v8/firebase.remoteconfig.RemoteConfig)

### storage

  * storage ( url  ? :  string ) :  [ Storage ](/docs/reference/js/v8/firebase.storage.Storage)
  * Gets the [`Storage`](/docs/reference/js/v8/firebase.storage.Storage) service for the current app, optionally initialized with a custom storage bucket.

example

        var storage = app.storage();
        // The above is shorthand for:
        // var storage = firebase.storage(app);

example

        var storage = app.storage("gs://your-app.appspot.com");

#### Parameters

    * ##### Optional url: string

The gs:// url to your Firebase Storage Bucket. If not passed, uses the app's default Storage Bucket.

#### Returns [Storage](/docs/reference/js/v8/firebase.storage.Storage)
